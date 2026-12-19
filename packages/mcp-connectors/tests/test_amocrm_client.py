from __future__ import annotations

import json
import socket

import pytest

from fake_amocrm import API_PREFIX, TEST_TOKEN, FakeAmoCRMServer
from agentsfera_mcp.amocrm.client import (
    API_PREFIX as CLIENT_API_PREFIX,
    BASE_URL_ENV,
    BASE_URL_EXAMPLE,
    DEFAULT_LIST_LIMIT,
    MAX_LIST_LIMIT,
    TOKEN_ENV,
    AmoCRMClient,
)
from agentsfera_mcp.runtime import USER_AGENT, ConfigError, ConnectorError


@pytest.fixture
def fake_amocrm():
    with FakeAmoCRMServer(TEST_TOKEN) as server:
        yield server


def make_client(server: FakeAmoCRMServer, **kwargs) -> AmoCRMClient:
    return AmoCRMClient(token=TEST_TOKEN, base_url=server.base_url, **kwargs)


def test_get_account_sends_bearer_header(fake_amocrm):
    client = make_client(fake_amocrm)
    try:
        account = client.get_account()
    finally:
        client.close()
    assert account["id"] == 31123456
    assert account["name"] == "Ромашка"
    assert len(fake_amocrm.requests) == 1
    request = fake_amocrm.requests[0]
    assert request.http_method == "GET"
    assert request.path == f"{API_PREFIX}/account"
    assert request.query == {}
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == USER_AGENT
    assert TEST_TOKEN not in request.path


def test_list_leads_sends_page_limit_and_query(fake_amocrm):
    client = make_client(fake_amocrm)
    try:
        payload = client.list_leads(search="сделка", page=2, limit=1)
    finally:
        client.close()
    assert payload["_page"] == 2
    assert [lead["id"] for lead in payload["_embedded"]["leads"]] == [14460]
    assert "next" not in payload["_links"]
    request = fake_amocrm.requests[-1]
    assert request.path == f"{API_PREFIX}/leads"
    assert request.query == {"page": "2", "limit": "1", "query": "сделка"}
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"


def test_list_leads_without_search_sends_only_paging_and_reports_next(fake_amocrm):
    client = make_client(fake_amocrm)
    try:
        payload = client.list_leads(limit=2)
    finally:
        client.close()
    assert [lead["id"] for lead in payload["_embedded"]["leads"]] == [19619, 14460]
    assert payload["_page"] == 1
    assert payload["_links"]["next"]["href"].endswith("/api/v4/leads?page=2&limit=2")
    assert fake_amocrm.requests[-1].query == {"page": "1", "limit": "2"}


def test_list_leads_empty_204_is_an_empty_page(fake_amocrm):
    client = make_client(fake_amocrm)
    try:
        payload = client.list_leads(search="несуществующая сделка")
    finally:
        client.close()
    assert payload == {"_page": 1, "_embedded": {"leads": []}}


def test_get_lead_returns_lead_from_documented_path(fake_amocrm):
    client = make_client(fake_amocrm)
    try:
        lead = client.get_lead(19619)
    finally:
        client.close()
    assert lead["id"] == 19619
    assert lead["name"] == "Сделка для примера"
    request = fake_amocrm.requests[-1]
    assert request.path == f"{API_PREFIX}/leads/19619"
    assert request.query == {}


def test_get_lead_204_means_lead_not_found(fake_amocrm):
    client = make_client(fake_amocrm)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_lead(999)
    finally:
        client.close()
    assert str(excinfo.value) == "amoCRM returned no lead with id 999"


def test_list_pipelines_returns_pipelines_with_statuses(fake_amocrm):
    client = make_client(fake_amocrm)
    try:
        payload = client.list_pipelines()
    finally:
        client.close()
    assert payload["_total_items"] == 2
    assert [pipeline["id"] for pipeline in payload["_embedded"]["pipelines"]] == [3177727, 1300]
    assert len(payload["_embedded"]["pipelines"][0]["_embedded"]["statuses"]) == 3
    assert fake_amocrm.requests[-1].path == f"{API_PREFIX}/leads/pipelines"


def test_list_contacts_sends_query_and_paging(fake_amocrm):
    client = make_client(fake_amocrm)
    try:
        payload = client.list_contacts(search="ромашка", page=1, limit=5)
    finally:
        client.close()
    assert [contact["id"] for contact in payload["_embedded"]["contacts"]] == [7143601]
    request = fake_amocrm.requests[-1]
    assert request.path == f"{API_PREFIX}/contacts"
    assert request.query == {"page": "1", "limit": "5", "query": "ромашка"}


def test_unauthorized_error_uses_problem_detail_and_redacts_token(fake_amocrm):
    fake_amocrm.override(
        "/account",
        status=401,
        body=json.dumps(
            {
                "title": "Unauthorized",
                "type": "https://httpstatus.es/401",
                "status": 401,
                "detail": f"Invalid access token {TEST_TOKEN}",
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_amocrm)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_account()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "amoCRM API error 401: Invalid access token *** "
        "(check AMOCRM_ACCESS_TOKEN: the token is invalid or expired)"
    )
    assert TEST_TOKEN not in message


def test_validation_error_detail_includes_field_errors(fake_amocrm):
    fake_amocrm.override(
        "/leads",
        status=400,
        body=json.dumps(
            {
                "validation-errors": [
                    {
                        "request_id": "0",
                        "errors": [
                            {
                                "code": "NotSupportedChoice",
                                "path": "limit",
                                "detail": "The value you selected is not a valid choice.",
                            }
                        ],
                    }
                ],
                "title": "Bad Request",
                "status": 400,
                "detail": "Request validation failed",
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_amocrm)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_leads()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "amoCRM API error 400: Request validation failed; limit: The value you selected is not a valid choice. "
        "(check the request parameters)"
    )


def test_rate_limit_error_has_hint(fake_amocrm):
    fake_amocrm.override(
        "/leads",
        status=429,
        body=json.dumps(
            {
                "title": "Too Many Requests",
                "status": 429,
                "detail": "Превышено допустимое количество запросов в секунду",
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_amocrm)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_leads()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "amoCRM API error 429: Превышено допустимое количество запросов в секунду "
        "(amoCRM limits request rate; wait and retry later)"
    )


@pytest.mark.parametrize(
    ("status", "detail", "hint"),
    [
        (402, "Аккаунт не оплачен", "the amoCRM account subscription is not paid"),
        (403, "Доступ запрещён", "access denied: check the token's scopes and the account IP whitelist"),
        (404, "Лид не найден", "check AMOCRM_BASE_URL, the resource path and the entity id"),
    ],
)
def test_status_error_hints(fake_amocrm, status, detail, hint):
    fake_amocrm.override(
        "/leads/19619",
        status=status,
        body=json.dumps({"title": "Error", "status": status, "detail": detail}, ensure_ascii=False),
    )
    client = make_client(fake_amocrm)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_lead(19619)
    finally:
        client.close()
    assert str(excinfo.value) == f"amoCRM API error {status}: {detail} ({hint})"


def test_error_title_is_used_when_detail_is_missing(fake_amocrm):
    fake_amocrm.override("/account", status=403, body=json.dumps({"title": "Forbidden", "status": 403}))
    client = make_client(fake_amocrm)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_account()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "amoCRM API error 403: Forbidden "
        "(access denied: check the token's scopes and the account IP whitelist)"
    )


def test_non_json_server_error_is_actionable(fake_amocrm):
    fake_amocrm.override("/account", status=502, body="<html>Bad Gateway</html>", content_type="text/html")
    client = make_client(fake_amocrm)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_account()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "amoCRM API error 502: unexpected non-JSON response (Bad Gateway) (amoCRM service error; retry later)"
    )
    assert TEST_TOKEN not in message


def test_non_json_success_response_is_reported(fake_amocrm):
    fake_amocrm.override("/account", status=200, body="<html>OK</html>", content_type="text/html")
    client = make_client(fake_amocrm)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_account()
    finally:
        client.close()
    assert str(excinfo.value) == "amoCRM API error 200: unexpected non-JSON response (OK)"


def test_non_object_success_response_is_reported(fake_amocrm):
    fake_amocrm.override("/account", status=200, body="[]")
    client = make_client(fake_amocrm)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_account()
    finally:
        client.close()
    assert str(excinfo.value) == "amoCRM API error 200: unexpected response without a JSON object (OK)"


@pytest.mark.parametrize(
    ("path", "body", "call", "expected"),
    [
        (
            "/account",
            {"name": "no id"},
            lambda client: client.get_account(),
            "amoCRM API returned an unexpected /account response",
        ),
        (
            "/leads",
            {"_embedded": {"leads": "nope"}},
            lambda client: client.list_leads(),
            "amoCRM API returned an unexpected /api/v4/leads response",
        ),
        (
            "/leads",
            {"_embedded": {"leads": [{"id": 1}, "not-a-dict"]}},
            lambda client: client.list_leads(),
            "amoCRM API returned an unexpected /api/v4/leads response",
        ),
        (
            "/leads/19619",
            {"name": "no id"},
            lambda client: client.get_lead(19619),
            "amoCRM API returned an unexpected lead response",
        ),
        (
            "/leads/pipelines",
            {"_embedded": {}},
            lambda client: client.list_pipelines(),
            "amoCRM API returned an unexpected /api/v4/leads/pipelines response",
        ),
        (
            "/contacts",
            {"_embedded": {"contacts": {}}},
            lambda client: client.list_contacts(),
            "amoCRM API returned an unexpected /api/v4/contacts response",
        ),
    ],
)
def test_unexpected_result_shapes_are_reported(fake_amocrm, path, body, call, expected):
    fake_amocrm.override(path, status=200, body=json.dumps(body, ensure_ascii=False))
    client = make_client(fake_amocrm)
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
    base_url = f"http://127.0.0.1:{port}"
    client = AmoCRMClient(token=TEST_TOKEN, base_url=base_url)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_account()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert f"Could not connect to amoCRM API at {base_url} while calling /account" in message


def test_from_env_requires_token_and_base_url(monkeypatch):
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    monkeypatch.delenv(BASE_URL_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        AmoCRMClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable AMOCRM_ACCESS_TOKEN is not set" in message
    assert "long-lived access token" in message
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    with pytest.raises(ConfigError) as excinfo:
        AmoCRMClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable AMOCRM_BASE_URL is not set" in message
    assert BASE_URL_EXAMPLE in message


def test_from_env_uses_token_and_base_url(fake_amocrm, monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    monkeypatch.setenv(BASE_URL_ENV, fake_amocrm.base_url)
    client = AmoCRMClient.from_env()
    try:
        account = client.get_account()
    finally:
        client.close()
    assert account["id"] == 31123456
    request = fake_amocrm.requests[-1]
    assert request.path == f"{API_PREFIX}/account"
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"


@pytest.mark.parametrize(
    "base_url",
    [
        "http://example.amocrm.ru",
        "ftp://example.amocrm.ru",
        "https://example.amocrm.ru/api/v4",
        "https://user:password@example.amocrm.ru",
        "https://example.amocrm.ru/?query=1",
        "https://example.amocrm.ru/#fragment",
        "not-a-url",
    ],
)
def test_base_url_requires_https_and_portal_origin(base_url):
    with pytest.raises(ConfigError) as excinfo:
        AmoCRMClient(token=TEST_TOKEN, base_url=base_url)
    message = str(excinfo.value)
    assert message.startswith(f"{BASE_URL_ENV} must be an https portal URL")
    assert BASE_URL_EXAMPLE in message


@pytest.mark.parametrize("base_url", ["http://127.0.0.1:8080", "http://localhost:8080", "http://[::1]:8080"])
def test_base_url_allows_loopback_http(base_url):
    client = AmoCRMClient(token=TEST_TOKEN, base_url=base_url + "/")
    client.close()


def test_base_url_trailing_slash_is_stripped(fake_amocrm):
    client = AmoCRMClient(token=TEST_TOKEN, base_url=fake_amocrm.base_url + "/")
    try:
        assert client.get_account()["id"] == 31123456
    finally:
        client.close()
    assert fake_amocrm.requests[-1].path == f"{API_PREFIX}/account"


def test_defaults_are_verified_official_values():
    assert TOKEN_ENV == "AMOCRM_ACCESS_TOKEN"
    assert BASE_URL_ENV == "AMOCRM_BASE_URL"
    assert CLIENT_API_PREFIX == "/api/v4"
    assert BASE_URL_EXAMPLE == "https://example.amocrm.ru"
    assert DEFAULT_LIST_LIMIT == 20
    assert MAX_LIST_LIMIT == 50


def test_blank_token_is_rejected():
    with pytest.raises(ConfigError) as excinfo:
        AmoCRMClient(token="   ", base_url="https://example.amocrm.ru")
    assert "AMOCRM_ACCESS_TOKEN" in str(excinfo.value)
