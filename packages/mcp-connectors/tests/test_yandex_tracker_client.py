from __future__ import annotations

import json
import socket

import pytest

from fake_yandex_tracker import API_PREFIX, TEST_ORG_ID, TEST_TOKEN, FakeYandexTrackerServer
from agentsfera_mcp.runtime import USER_AGENT, ConfigError, ConnectorError
from agentsfera_mcp.yandex_tracker.client import (
    API_BASE_ENV,
    AUTH_SCHEME_ENV,
    CLOUD_ORG_HEADER,
    DEFAULT_API_BASE,
    DEFAULT_AUTH_SCHEME,
    DEFAULT_LIST_LIMIT,
    DEFAULT_ORG_HEADER,
    MAX_LIST_LIMIT,
    ORG_HEADER_ENV,
    ORG_ID_ENV,
    TOKEN_ENV,
    YandexTrackerClient,
)


@pytest.fixture
def fake_tracker():
    with FakeYandexTrackerServer(TEST_TOKEN, TEST_ORG_ID) as server:
        yield server


def make_client(server: FakeYandexTrackerServer, **kwargs) -> YandexTrackerClient:
    return YandexTrackerClient(
        token=TEST_TOKEN,
        org_id=TEST_ORG_ID,
        api_base=server.base_url,
        **kwargs,
    )


def test_get_myself_sends_oauth_header_and_org_header(fake_tracker):
    client = make_client(fake_tracker)
    try:
        myself = client.get_myself()
    finally:
        client.close()
    assert myself["uid"] == 1200001
    assert myself["login"] == "username"
    assert len(fake_tracker.requests) == 1
    request = fake_tracker.requests[0]
    assert request.http_method == "GET"
    assert request.path == f"{API_PREFIX}/myself"
    assert request.query == {}
    assert request.body == ""
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["x-org-id"] == TEST_ORG_ID
    assert "x-cloud-org-id" not in request.headers
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == USER_AGENT
    assert TEST_TOKEN not in request.path


def test_bearer_auth_scheme_sends_bearer_header():
    with FakeYandexTrackerServer(TEST_TOKEN, TEST_ORG_ID, auth_scheme="Bearer") as server:
        client = make_client(server, auth_scheme="Bearer")
        try:
            myself = client.get_myself()
        finally:
            client.close()
        assert myself["login"] == "username"
        assert server.requests[-1].headers["authorization"] == f"Bearer {TEST_TOKEN}"


def test_cloud_org_header_sends_x_cloud_org_id():
    with FakeYandexTrackerServer(TEST_TOKEN, TEST_ORG_ID, org_header="X-Cloud-Org-ID") as server:
        client = make_client(server, org_header="X-Cloud-Org-ID")
        try:
            client.get_myself()
        finally:
            client.close()
        headers = server.requests[-1].headers
        assert headers["x-cloud-org-id"] == TEST_ORG_ID
        assert "x-org-id" not in headers


def test_search_issues_posts_filter_with_per_page_and_page(fake_tracker):
    client = make_client(fake_tracker)
    try:
        result = client.search_issues(queue="TEST", status="open", page=2, limit=1)
    finally:
        client.close()
    assert [item["key"] for item in result["items"]] == ["TEST-3"]
    assert result["page"] == 2
    assert result["total"] == 2
    assert result["pages"] == 2
    request = fake_tracker.requests[-1]
    assert request.http_method == "POST"
    assert request.path == f"{API_PREFIX}/issues/_search"
    assert request.query == {"perPage": "1", "page": "2"}
    assert request.json_body == {"filter": {"queue": "TEST", "status": "open"}}
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["content-type"].startswith("application/json")


def test_search_issues_with_query_string(fake_tracker):
    client = make_client(fake_tracker)
    try:
        result = client.search_issues(query="интеграцию", limit=5)
    finally:
        client.close()
    assert [item["key"] for item in result["items"]] == ["TEST-2"]
    assert result["total"] == 1
    assert result["pages"] == 1
    request = fake_tracker.requests[-1]
    assert request.query == {"perPage": "5", "page": "1"}
    assert request.json_body == {"query": "интеграцию"}


def test_search_issues_empty_filter_matches_all_pages(fake_tracker):
    client = make_client(fake_tracker)
    try:
        result = client.search_issues(limit=2)
    finally:
        client.close()
    assert [item["key"] for item in result["items"]] == ["TEST-1", "TEST-2"]
    assert result["total"] == 4
    assert result["pages"] == 2
    assert fake_tracker.requests[-1].json_body == {"filter": {}}


def test_search_issues_assignee_empty_filter(fake_tracker):
    client = make_client(fake_tracker)
    try:
        result = client.search_issues(assignee="empty()")
    finally:
        client.close()
    assert [item["key"] for item in result["items"]] == ["TEST-2"]
    assert fake_tracker.requests[-1].json_body == {"filter": {"assignee": "empty()"}}


def test_search_issues_rejects_query_combined_with_filter(fake_tracker):
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.search_issues(query="Queue: TEST", queue="TEST")
    finally:
        client.close()
    assert "Pass either query or queue/status/assignee filter fields, not both" in str(excinfo.value)
    assert fake_tracker.requests == []


def test_get_issue_returns_issue_and_encodes_path(fake_tracker):
    client = make_client(fake_tracker)
    try:
        issue = client.get_issue("TEST-1")
    finally:
        client.close()
    assert issue["key"] == "TEST-1"
    assert issue["summary"] == "Настроить выгрузку отчёта"
    request = fake_tracker.requests[-1]
    assert request.http_method == "GET"
    assert request.path == f"{API_PREFIX}/issues/TEST-1"
    assert request.query == {}


@pytest.mark.parametrize("issue_key", ["", "TEST/1", "TEST 1", "ТЕСТ-1", "x" * 51])
def test_get_issue_rejects_invalid_keys(fake_tracker, issue_key):
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_issue(issue_key)
    finally:
        client.close()
    assert "issue key may contain only letters, digits, underscores and hyphens" in str(excinfo.value)
    assert fake_tracker.requests == []


def test_create_issue_posts_documented_body(fake_tracker):
    client = make_client(fake_tracker)
    try:
        issue = client.create_issue(
            queue="TEST",
            summary="Новая задача",
            description="Проверить настройки",
            issue_type="bug",
        )
    finally:
        client.close()
    assert issue["key"] == "TEST-4"
    assert issue["id"] == "600000000000000000000005"
    assert issue["summary"] == "Новая задача"
    assert issue["type"]["key"] == "bug"
    assert len(fake_tracker.issues) == 5
    request = fake_tracker.requests[-1]
    assert request.http_method == "POST"
    assert request.path == f"{API_PREFIX}/issues"
    assert request.query == {}
    assert request.json_body == {
        "queue": "TEST",
        "summary": "Новая задача",
        "description": "Проверить настройки",
        "type": "bug",
    }
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["x-org-id"] == TEST_ORG_ID


def test_create_issue_minimal_body_omits_optional_fields(fake_tracker):
    client = make_client(fake_tracker)
    try:
        issue = client.create_issue(queue="DEV", summary="Вторая задача")
    finally:
        client.close()
    assert issue["key"] == "DEV-2"
    assert issue["type"]["key"] == "task"
    assert fake_tracker.requests[-1].json_body == {"queue": "DEV", "summary": "Вторая задача"}


def test_create_issue_rejects_blank_fields(fake_tracker):
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.create_issue(queue="   ", summary="Задача")
    finally:
        client.close()
    assert str(excinfo.value) == "Yandex Tracker queue and summary must not be empty"
    assert fake_tracker.requests == []


def test_list_queues_reads_pagination_headers(fake_tracker):
    client = make_client(fake_tracker)
    try:
        result = client.list_queues(limit=1, page=1)
    finally:
        client.close()
    assert [item["key"] for item in result["items"]] == ["TEST"]
    assert result["total"] == 2
    assert result["pages"] == 2
    request = fake_tracker.requests[-1]
    assert request.path == f"{API_PREFIX}/queues"
    assert request.query == {"perPage": "1", "page": "1"}


def test_unauthorized_error_is_actionable_and_redacts_token(fake_tracker):
    fake_tracker.override(
        "/myself",
        status=401,
        body=json.dumps(
            {
                "errors": "Unauthorized",
                "errorMessages": [f"Unauthorized: token {TEST_TOKEN} is invalid"],
                "statusCode": 401,
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_myself()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "Yandex Tracker API error 401: Unauthorized: token *** is invalid "
        "(check YANDEX_TRACKER_TOKEN and YANDEX_TRACKER_ORG_ID: the token is invalid or expired, "
        "or the organization header does not match)"
    )
    assert TEST_TOKEN not in message


def test_errors_object_is_used_when_error_messages_are_missing(fake_tracker):
    fake_tracker.override(
        "/queues",
        status=403,
        body=json.dumps({"errors": {"access": "Forbidden"}, "statusCode": 403}, ensure_ascii=False),
    )
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_queues()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "Yandex Tracker API error 403: access: Forbidden "
        "(the user has no permission for this operation in Yandex Tracker)"
    )


def test_not_found_error_has_hint(fake_tracker):
    fake_tracker.override(
        "/issues/TEST-1",
        status=404,
        body=json.dumps(
            {"errors": {"issue": "Issue not found"}, "errorMessages": ["Issue not found"], "statusCode": 404},
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_issue("TEST-1")
    finally:
        client.close()
    assert str(excinfo.value) == (
        "Yandex Tracker API error 404: Issue not found "
        "(check YANDEX_TRACKER_API_BASE, the resource path and the issue key)"
    )


def test_rate_limit_error_has_hint(fake_tracker):
    fake_tracker.override(
        "/issues/_search",
        status=429,
        body=json.dumps(
            {"errors": "Too Many Requests", "errorMessages": ["Too many requests"], "statusCode": 429},
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.search_issues()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "Yandex Tracker API error 429: Too many requests "
        "(Yandex Tracker limits request rate; wait and retry later)"
    )


def test_non_json_server_error_is_actionable(fake_tracker):
    fake_tracker.override("/myself", status=502, body="<html>Bad Gateway</html>", content_type="text/html")
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_myself()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "Yandex Tracker API error 502: unexpected non-JSON response (Bad Gateway) "
        "(Yandex Tracker service error; retry later)"
    )
    assert TEST_TOKEN not in message


def test_non_json_success_response_is_reported(fake_tracker):
    fake_tracker.override("/myself", status=200, body="<html>OK</html>", content_type="text/html")
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_myself()
    finally:
        client.close()
    assert str(excinfo.value) == "Yandex Tracker API error 200: unexpected non-JSON response (OK)"


@pytest.mark.parametrize(
    ("path", "body", "call", "expected"),
    [
        (
            "/myself",
            {},
            lambda client: client.get_myself(),
            "Yandex Tracker API returned an unexpected /myself response",
        ),
        (
            "/issues/_search",
            {"not": "list"},
            lambda client: client.search_issues(),
            "Yandex Tracker API returned an unexpected /issues/_search response",
        ),
        (
            "/issues/_search",
            [1],
            lambda client: client.search_issues(),
            "Yandex Tracker API returned an unexpected /issues/_search response",
        ),
        (
            "/issues/TEST-1",
            {"summary": "no key"},
            lambda client: client.get_issue("TEST-1"),
            "Yandex Tracker API returned an unexpected issue response for TEST-1",
        ),
        (
            "/issues",
            {"summary": "no key"},
            lambda client: client.create_issue(queue="TEST", summary="Задача"),
            "Yandex Tracker API returned an unexpected /issues response",
        ),
        (
            "/queues",
            {"not": "list"},
            lambda client: client.list_queues(),
            "Yandex Tracker API returned an unexpected /queues response",
        ),
    ],
)
def test_unexpected_result_shapes_are_reported(fake_tracker, path, body, call, expected):
    fake_tracker.override(path, status=200, body=json.dumps(body, ensure_ascii=False))
    client = make_client(fake_tracker)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            call(client)
    finally:
        client.close()
    assert str(excinfo.value) == expected


def test_network_error_on_refused_connection_redacts_token():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    api_base = f"http://127.0.0.1:{port}/v3"
    client = YandexTrackerClient(token=TEST_TOKEN, org_id=TEST_ORG_ID, api_base=api_base)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_myself()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert f"Could not connect to Yandex Tracker API at {api_base} while calling /myself" in message


def test_from_env_requires_token_and_org_id(monkeypatch, fake_tracker):
    for name in (TOKEN_ENV, ORG_ID_ENV, ORG_HEADER_ENV, AUTH_SCHEME_ENV, API_BASE_ENV):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        YandexTrackerClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable YANDEX_TRACKER_TOKEN is not set" in message
    assert "oauth.yandex.ru" in message
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    with pytest.raises(ConfigError) as excinfo:
        YandexTrackerClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable YANDEX_TRACKER_ORG_ID is not set" in message
    assert "tracker.yandex.ru/admin/orgs" in message


def test_from_env_uses_defaults(fake_tracker, monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    monkeypatch.setenv(ORG_ID_ENV, TEST_ORG_ID)
    monkeypatch.setenv(API_BASE_ENV, fake_tracker.base_url)
    monkeypatch.delenv(ORG_HEADER_ENV, raising=False)
    monkeypatch.delenv(AUTH_SCHEME_ENV, raising=False)
    client = YandexTrackerClient.from_env()
    try:
        myself = client.get_myself()
    finally:
        client.close()
    assert myself["login"] == "username"
    request = fake_tracker.requests[-1]
    assert request.path == f"{API_PREFIX}/myself"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["x-org-id"] == TEST_ORG_ID


def test_from_env_reads_org_header_and_auth_scheme_overrides(monkeypatch):
    with FakeYandexTrackerServer(TEST_TOKEN, TEST_ORG_ID, org_header="X-Cloud-Org-ID", auth_scheme="Bearer") as server:
        monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
        monkeypatch.setenv(ORG_ID_ENV, TEST_ORG_ID)
        monkeypatch.setenv(API_BASE_ENV, server.base_url)
        monkeypatch.setenv(ORG_HEADER_ENV, "x-cloud-org-id")
        monkeypatch.setenv(AUTH_SCHEME_ENV, "bearer")
        client = YandexTrackerClient.from_env()
        try:
            client.get_myself()
        finally:
            client.close()
        headers = server.requests[-1].headers
        assert headers["authorization"] == f"Bearer {TEST_TOKEN}"
        assert headers["x-cloud-org-id"] == TEST_ORG_ID
        assert "x-org-id" not in headers


def test_invalid_org_header_and_auth_scheme_are_rejected(monkeypatch):
    with pytest.raises(ConfigError) as excinfo:
        YandexTrackerClient(token=TEST_TOKEN, org_id=TEST_ORG_ID, org_header="X-Other-ID")
    assert str(excinfo.value) == "YANDEX_TRACKER_ORG_HEADER must be X-Org-ID or X-Cloud-Org-ID"
    with pytest.raises(ConfigError) as excinfo:
        YandexTrackerClient(token=TEST_TOKEN, org_id=TEST_ORG_ID, auth_scheme="Basic")
    assert str(excinfo.value) == "YANDEX_TRACKER_AUTH_SCHEME must be OAuth or Bearer"
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    monkeypatch.setenv(ORG_ID_ENV, TEST_ORG_ID)
    monkeypatch.setenv(ORG_HEADER_ENV, "X-Wrong")
    with pytest.raises(ConfigError) as excinfo:
        YandexTrackerClient.from_env()
    assert "YANDEX_TRACKER_ORG_HEADER" in str(excinfo.value)


@pytest.mark.parametrize(
    "api_base",
    [
        "http://api.tracker.yandex.net/v3",
        "ftp://api.tracker.yandex.net/v3",
        "https://user:password@api.tracker.yandex.net/v3",
        "https://api.tracker.yandex.net/v3?query=1",
        "https://api.tracker.yandex.net/v3#fragment",
        "not-a-url",
    ],
)
def test_api_base_requires_https_except_loopback(api_base):
    with pytest.raises(ConfigError) as excinfo:
        YandexTrackerClient(token=TEST_TOKEN, org_id=TEST_ORG_ID, api_base=api_base)
    message = str(excinfo.value)
    assert message.startswith("YANDEX_TRACKER_API_BASE must be an https URL")
    assert DEFAULT_API_BASE in message


@pytest.mark.parametrize("api_base", ["http://127.0.0.1:8080/v3", "http://localhost:8080/v3", "http://[::1]:8080/v3"])
def test_api_base_allows_loopback_http(api_base):
    client = YandexTrackerClient(token=TEST_TOKEN, org_id=TEST_ORG_ID, api_base=api_base + "/")
    client.close()


def test_api_base_trailing_slash_is_stripped(fake_tracker):
    client = YandexTrackerClient(
        token=TEST_TOKEN,
        org_id=TEST_ORG_ID,
        api_base=fake_tracker.base_url + "/",
    )
    try:
        assert client.get_myself()["login"] == "username"
    finally:
        client.close()
    assert fake_tracker.requests[-1].path == f"{API_PREFIX}/myself"


def test_defaults_are_verified_official_values():
    assert TOKEN_ENV == "YANDEX_TRACKER_TOKEN"
    assert ORG_ID_ENV == "YANDEX_TRACKER_ORG_ID"
    assert ORG_HEADER_ENV == "YANDEX_TRACKER_ORG_HEADER"
    assert AUTH_SCHEME_ENV == "YANDEX_TRACKER_AUTH_SCHEME"
    assert API_BASE_ENV == "YANDEX_TRACKER_API_BASE"
    assert DEFAULT_API_BASE == "https://api.tracker.yandex.net/v3"
    assert DEFAULT_ORG_HEADER == "X-Org-ID"
    assert CLOUD_ORG_HEADER == "X-Cloud-Org-ID"
    assert DEFAULT_AUTH_SCHEME == "OAuth"
    assert DEFAULT_LIST_LIMIT == 20
    assert MAX_LIST_LIMIT == 50


def test_blank_token_and_org_id_are_rejected():
    with pytest.raises(ConfigError) as excinfo:
        YandexTrackerClient(token="   ", org_id=TEST_ORG_ID)
    assert "YANDEX_TRACKER_TOKEN" in str(excinfo.value)
    with pytest.raises(ConfigError) as excinfo:
        YandexTrackerClient(token=TEST_TOKEN, org_id="   ")
    assert "YANDEX_TRACKER_ORG_ID" in str(excinfo.value)
