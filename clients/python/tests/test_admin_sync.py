from __future__ import annotations

from unittest.mock import Mock

import pytest

from cien_agent_sdk.admin.sync import AdminSyncAPI
from cien_agent_sdk.transport import HTTPTransport


def test_list_supports_sync_token_filter(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=200,
        content=b"[]",
        headers={"content-type": "application/json"},
        json=Mock(return_value=[]),
    )
    transport = HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True)
    api = AdminSyncAPI(transport)

    api.list(sync_token="token-123")

    params = session.request.call_args.kwargs["params"]
    assert params["sync_token"] == "token-123"
    assert "coid" not in params or params["coid"] is None


def test_list_requires_coid_or_sync_token(base_url: str) -> None:
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=Mock()))
    with pytest.raises(ValueError, match="Either coid or sync_token is required"):
        api.list()


def test_get_by_sync_token_returns_first_record(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=200,
        content=b'{"id":1}',
        headers={"content-type": "application/json"},
        json=Mock(return_value={"id": 1}),
    )
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True))

    result = api.get_by_sync_token("token-abc")

    assert result == {"id": 1}
    called_url = session.request.call_args.kwargs["url"]
    assert called_url.endswith("/api/admin/sync/by-token/token-abc")


def test_get_by_sync_token_returns_none_when_not_found(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=404,
        content=b'{"detail":"Sync record not found"}',
        headers={"content-type": "application/json"},
        json=Mock(return_value={"detail": "Sync record not found"}),
    )
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True))

    result = api.get_by_sync_token("missing-token")

    assert result is None


def test_reset_posts_expected_payload(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=200,
        content=b'{"message":"success"}',
        headers={"content-type": "application/json"},
        json=Mock(return_value={"message": "success"}),
    )
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True))

    result = api.reset(sync_id=123, crm_entity="Account", reset_delta=False)

    assert result == {"message": "success"}
    called_url = session.request.call_args.kwargs["url"]
    payload = session.request.call_args.kwargs["json"]
    assert called_url.endswith("/api/admin/sync/reset")
    assert payload == {"sync_id": 123, "crm_entity": "Account", "reset_delta": False}


def test_list_is_cached_briefly(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=200,
        content=b"[]",
        headers={"content-type": "application/json"},
        json=Mock(return_value=[]),
    )
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True))

    api.list(coid="co-1")
    api.list(coid="co-1")

    assert session.request.call_count == 1


def test_get_is_cached_briefly(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=200,
        content=b'{"id":123}',
        headers={"content-type": "application/json"},
        json=Mock(return_value={"id": 123}),
    )
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True))

    api.get(123)
    api.get(123)

    assert session.request.call_count == 1


def test_resolve_box_access_token_is_uncached(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=200,
        content=b'{"access_token":"connected-user-token"}',
        headers={"content-type": "application/json"},
        json=Mock(return_value={"access_token": "connected-user-token"}),
    )
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True))

    assert api.resolve_box_access_token(235) == "connected-user-token"
    assert api.resolve_box_access_token(235) == "connected-user-token"

    assert session.request.call_count == 2
    assert session.request.call_args.kwargs["url"].endswith("/api/admin/sync/235/box-access-token")


def test_resolve_box_access_token_can_verify_a_folder_before_it_is_saved(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=200,
        content=b'{"access_token":"t"}',
        headers={"content-type": "application/json"},
        json=Mock(return_value={"access_token": "t"}),
    )
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True))

    api.resolve_box_access_token(235, folder_id="777")
    assert session.request.call_args.kwargs["json"] == {"folder_id": "777"}

    api.resolve_box_access_token(235)
    assert session.request.call_args.kwargs.get("json") is None


def test_resolve_box_access_token_rejects_empty_response(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=200,
        content=b'{"access_token":""}',
        headers={"content-type": "application/json"},
        json=Mock(return_value={"access_token": ""}),
    )
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True))

    with pytest.raises(ValueError, match="Box access token response was empty"):
        api.resolve_box_access_token(235)


def test_update_invalidates_cached_sync_record_and_list(base_url: str) -> None:
    session = Mock()
    session.request.return_value = Mock(
        status_code=200,
        content=b'{"id":123}',
        headers={"content-type": "application/json"},
        json=Mock(return_value={"id": 123}),
    )
    transport = HTTPTransport(base_url=base_url, session=session, enable_metadata_cache=True)
    api = AdminSyncAPI(transport)

    api.get(123)
    api.list(coid="co-1")
    api.update(123, {"scheduled": False})
    api.get(123)
    api.list(coid="co-1")

    assert session.request.call_count == 5


def test_mapping_options_reads_server_contract(base_url: str) -> None:
    session = Mock()
    options = {"crm": ["salesforce", "custom"], "erp": ["custom"]}
    session.request.return_value = Mock(
        status_code=200, content=b'{}', headers={"content-type": "application/json"},
        json=Mock(return_value=options),
    )
    api = AdminSyncAPI(HTTPTransport(base_url=base_url, session=session))
    assert api.mapping_options() == options
    assert session.request.call_args.kwargs['url'].endswith('/api/admin/sync/mapping-options')
