from __future__ import annotations

import json
import socket

import pytest

from fake_yclients import (
    ACCEPT,
    API_PREFIX,
    CATEGORY_ID,
    COMPANY_ID,
    OTHER_CATEGORY_ID,
    OTHER_COMPANY_ID,
    OTHER_STAFF_ID,
    STAFF_ID,
    TEST_PARTNER_TOKEN,
    TEST_USER_TOKEN,
    FakeYClientsServer,
)
from agentsfera_mcp.runtime import USER_AGENT, ConfigError, ConnectorError
from agentsfera_mcp.yclients.client import (
    ACCEPT as CLIENT_ACCEPT,
    API_BASE_ENV,
    DEFAULT_API_BASE,
    DEFAULT_COUNT,
    DEFAULT_PAGE,
    MAX_COUNT,
    PARTNER_TOKEN_ENV,
    USER_TOKEN_ENV,
    YClientsClient,
)

EXPECTED_AUTHORIZATION = f"Bearer {TEST_PARTNER_TOKEN}, User {TEST_USER_TOKEN}"
AUTHORIZATION_SUFFIX = f"{TEST_PARTNER_TOKEN}, User {TEST_USER_TOKEN}"


@pytest.fixture
def fake_yclients():
    with FakeYClientsServer(TEST_PARTNER_TOKEN, TEST_USER_TOKEN) as server:
        yield server


def make_client(server: FakeYClientsServer, *, user_token: str | None = TEST_USER_TOKEN, **kwargs) -> YClientsClient:
    return YClientsClient(
        partner_token=TEST_PARTNER_TOKEN,
        user_token=user_token,
        api_base=server.base_url,
        **kwargs,
    )


def test_list_companies_sends_legacy_auth_header_accept_and_paging(fake_yclients):
    client = make_client(fake_yclients)
    try:
        payload = client.list_companies()
    finally:
        client.close()
    assert payload["success"] is True
    assert [company["id"] for company in payload["data"]] == ["37532", "1051"]
    assert payload["meta"] == {}
    assert fake_yclients.authorization == EXPECTED_AUTHORIZATION
    request = fake_yclients.requests[-1]
    assert request.http_method == "GET"
    assert request.path == f"{API_PREFIX}/companies"
    assert request.query == {"page": "1", "count": "20"}
    assert request.headers["authorization"] == EXPECTED_AUTHORIZATION
    assert request.headers["accept"] == CLIENT_ACCEPT == ACCEPT
    assert request.headers["content-type"] == "application/json"
    assert request.headers["user-agent"] == USER_AGENT
    assert TEST_PARTNER_TOKEN not in request.path
    assert TEST_USER_TOKEN not in request.path


def test_list_companies_uses_single_bearer_when_user_token_is_missing():
    with FakeYClientsServer(TEST_PARTNER_TOKEN, None) as server:
        client = make_client(server, user_token=None)
        try:
            payload = client.list_companies()
        finally:
            client.close()
        assert payload["success"] is True
        assert server.requests[-1].headers["authorization"] == f"Bearer {TEST_PARTNER_TOKEN}"


def test_list_companies_sends_city_filter(fake_yclients):
    client = make_client(fake_yclients)
    try:
        payload = client.list_companies(city_id=2)
    finally:
        client.close()
    assert [company["id"] for company in payload["data"]] == ["1051"]
    assert fake_yclients.requests[-1].query == {"city_id": "2", "page": "1", "count": "20"}


def test_list_companies_paginates(fake_yclients):
    client = make_client(fake_yclients)
    try:
        payload = client.list_companies(page=2, count=1)
    finally:
        client.close()
    assert [company["id"] for company in payload["data"]] == ["1051"]
    assert fake_yclients.requests[-1].query == {"page": "2", "count": "1"}


def test_get_company_calls_company_path_with_trailing_slash(fake_yclients):
    client = make_client(fake_yclients)
    try:
        payload = client.get_company(COMPANY_ID)
    finally:
        client.close()
    assert payload["data"]["id"] == COMPANY_ID
    assert payload["data"]["title"] == "Салон Аврора"
    request = fake_yclients.requests[-1]
    assert request.path == f"{API_PREFIX}/company/{COMPANY_ID}/"
    assert request.query == {}
    assert request.headers["authorization"] == EXPECTED_AUTHORIZATION


def test_list_staff_calls_staff_path(fake_yclients):
    client = make_client(fake_yclients)
    try:
        payload = client.list_staff(COMPANY_ID)
    finally:
        client.close()
    assert [member["id"] for member in payload["data"]] == [STAFF_ID, OTHER_STAFF_ID]
    assert payload["meta"] == {"total_count": 2}
    request = fake_yclients.requests[-1]
    assert request.path == f"{API_PREFIX}/company/{COMPANY_ID}/staff/"
    assert request.query == {}


def test_list_services_calls_services_path_and_filters(fake_yclients):
    client = make_client(fake_yclients)
    try:
        all_services = client.list_services(COMPANY_ID)
        by_staff = client.list_services(COMPANY_ID, staff_id=OTHER_STAFF_ID)
        by_category = client.list_services(COMPANY_ID, category_id=CATEGORY_ID)
    finally:
        client.close()
    assert [service["id"] for service in all_services["data"]] == ["83169", "83170"]
    assert [service["id"] for service in by_staff["data"]] == ["83170"]
    assert [service["id"] for service in by_category["data"]] == ["83169"]
    requests = fake_yclients.requests[-3:]
    assert [request.path for request in requests] == [f"{API_PREFIX}/company/{COMPANY_ID}/services/"] * 3
    assert requests[0].query == {}
    assert requests[1].query == {"staff_id": str(OTHER_STAFF_ID)}
    assert requests[2].query == {"category_id": str(CATEGORY_ID)}


def test_list_records_sends_paging_and_filters(fake_yclients):
    client = make_client(fake_yclients)
    try:
        payload = client.list_records(
            COMPANY_ID,
            page=1,
            count=2,
            staff_id=STAFF_ID,
            start_date="2026-01-01",
            end_date="2026-01-31",
        )
        defaults = client.list_records(COMPANY_ID)
    finally:
        client.close()
    assert [record["id"] for record in payload["data"]] == [2, 10]
    assert payload["meta"] == {"page": 1, "total_count": 2}
    assert [record["id"] for record in defaults["data"]] == [2, 9, 10]
    requests = fake_yclients.requests[-2:]
    assert requests[0].path == f"{API_PREFIX}/records/{COMPANY_ID}"
    assert requests[0].query == {
        "page": "1",
        "count": "2",
        "staff_id": str(STAFF_ID),
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
    }
    assert requests[1].query == {"page": "1", "count": "20"}


def test_authorization_error_is_actionable_and_redacts_tokens(fake_yclients):
    fake_yclients.override(
        "/companies",
        status=401,
        body=json.dumps(
            {
                "success": False,
                "data": None,
                "meta": {
                    "message": (
                        f"token={AUTHORIZATION_SUFFIX}; partner={TEST_PARTNER_TOKEN}; user={TEST_USER_TOKEN}"
                    )
                },
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_companies()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "YClients API error 401: token=***; partner=***; user=*** "
        "(check YCLIENTS_PARTNER_TOKEN and YCLIENTS_USER_TOKEN: the token is invalid or expired)"
    )
    assert TEST_PARTNER_TOKEN not in message
    assert TEST_USER_TOKEN not in message
    assert AUTHORIZATION_SUFFIX not in message


def test_forbidden_error_with_meta_errors_is_actionable(fake_yclients):
    fake_yclients.override(
        f"/company/{COMPANY_ID}",
        status=403,
        body=json.dumps(
            {
                "success": False,
                "data": None,
                "meta": {
                    "message": "Необходимо продлить лицензию в филиале",
                    "errors": [{"code": 403, "message": "Недостаточно прав"}],
                },
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_company(COMPANY_ID)
    finally:
        client.close()
    assert str(excinfo.value) == (
        "YClients API error 403: Необходимо продлить лицензию в филиале; [403] Недостаточно прав "
        "(the token has no access to this company or lacks permission for this operation in YClients)"
    )


def test_not_found_error_uses_meta_message(fake_yclients):
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_company(OTHER_COMPANY_ID)
    finally:
        client.close()
    assert str(excinfo.value) == (
        "YClients API error 404: Компания не найдена (check the company id and YCLIENTS_API_BASE)"
    )


def test_rate_limit_error_has_hint(fake_yclients):
    fake_yclients.override(
        f"/records/{COMPANY_ID}",
        status=429,
        body=json.dumps(
            {"success": False, "data": None, "meta": {"message": "Слишком много запросов"}},
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_records(COMPANY_ID)
    finally:
        client.close()
    assert str(excinfo.value) == (
        "YClients API error 429: Слишком много запросов "
        "(YClients rate limit exceeded (200 requests per minute per IP); wait and retry later)"
    )


def test_bad_request_error_has_hint(fake_yclients):
    fake_yclients.override(
        "/companies",
        status=400,
        body=json.dumps(
            {"success": False, "data": None, "meta": {"message": "Недопустимое значение фильтра"}},
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_companies(city_id=999)
    finally:
        client.close()
    assert str(excinfo.value) == (
        "YClients API error 400: Недопустимое значение фильтра (check the request parameters)"
    )


def test_success_false_with_http_200_is_reported(fake_yclients):
    fake_yclients.override(
        "/companies",
        status=200,
        body=json.dumps(
            {"success": False, "data": None, "meta": {"message": "Нет доступа"}},
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_companies()
    finally:
        client.close()
    assert str(excinfo.value) == "YClients API error 200: Нет доступа"


def test_top_level_errors_dictionary_is_reported(fake_yclients):
    fake_yclients.override(
        "/companies",
        status=400,
        body=json.dumps(
            {
                "success": False,
                "errors": {"filters": ["Недопустимое значение состояния фильтра"]},
                "meta": {},
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_companies()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "YClients API error 400: Недопустимое значение состояния фильтра (check the request parameters)"
    )


def test_non_json_server_error_is_actionable(fake_yclients):
    fake_yclients.override("/companies", status=502, body="<html>Bad Gateway</html>")
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_companies()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "YClients API error 502: unexpected non-JSON response (Bad Gateway) "
        "(YClients service error; retry later)"
    )
    assert TEST_PARTNER_TOKEN not in message
    assert TEST_USER_TOKEN not in message


def test_non_json_success_response_is_reported(fake_yclients):
    fake_yclients.override("/companies", status=200, body="<html>OK</html>")
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_companies()
    finally:
        client.close()
    assert str(excinfo.value) == "YClients API error 200: unexpected non-JSON response (OK)"


def test_non_object_success_response_is_reported(fake_yclients):
    fake_yclients.override("/companies", status=200, body="[]")
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_companies()
    finally:
        client.close()
    assert str(excinfo.value) == "YClients API error 200: unexpected response without a JSON object (OK)"


@pytest.mark.parametrize(
    ("path", "body", "call", "expected"),
    [
        (
            "/companies",
            {"success": True, "data": "nope", "meta": {}},
            lambda client: client.list_companies(),
            "YClients API returned an unexpected /companies response",
        ),
        (
            f"/company/{COMPANY_ID}",
            {"success": True, "data": [], "meta": {}},
            lambda client: client.get_company(COMPANY_ID),
            f"YClients API returned an unexpected /company/{COMPANY_ID}/ response",
        ),
        (
            f"/company/{COMPANY_ID}/staff",
            {"success": True, "data": [{"id": 1}, "not-a-dict"], "meta": {}},
            lambda client: client.list_staff(COMPANY_ID),
            f"YClients API returned an unexpected /company/{COMPANY_ID}/staff/ response",
        ),
        (
            f"/company/{COMPANY_ID}/services",
            {"success": True, "data": None, "meta": {}},
            lambda client: client.list_services(COMPANY_ID),
            f"YClients API returned an unexpected /company/{COMPANY_ID}/services/ response",
        ),
        (
            f"/records/{COMPANY_ID}",
            {"success": True, "data": {}, "meta": {}},
            lambda client: client.list_records(COMPANY_ID),
            f"YClients API returned an unexpected /records/{COMPANY_ID} response",
        ),
    ],
)
def test_unexpected_result_shapes_are_reported(fake_yclients, path, body, call, expected):
    fake_yclients.override(path, status=200, body=json.dumps(body, ensure_ascii=False))
    client = make_client(fake_yclients)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            call(client)
    finally:
        client.close()
    assert str(excinfo.value) == expected


def test_network_error_on_refused_connection_redacts_tokens():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    api_base = f"http://127.0.0.1:{port}/api/v1"
    client = YClientsClient(
        partner_token=TEST_PARTNER_TOKEN,
        user_token=TEST_USER_TOKEN,
        api_base=api_base,
    )
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_companies()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_PARTNER_TOKEN not in message
    assert TEST_USER_TOKEN not in message
    assert f"Could not connect to YClients API at {api_base} while calling /companies" in message


def test_from_env_requires_partner_token(monkeypatch):
    monkeypatch.delenv(PARTNER_TOKEN_ENV, raising=False)
    monkeypatch.delenv(USER_TOKEN_ENV, raising=False)
    monkeypatch.delenv(API_BASE_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        YClientsClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable YCLIENTS_PARTNER_TOKEN is not set" in message
    assert "API token" in message


def test_from_env_reads_user_token_and_api_base(fake_yclients, monkeypatch):
    monkeypatch.setenv(PARTNER_TOKEN_ENV, TEST_PARTNER_TOKEN)
    monkeypatch.setenv(USER_TOKEN_ENV, TEST_USER_TOKEN)
    monkeypatch.setenv(API_BASE_ENV, fake_yclients.base_url)
    client = YClientsClient.from_env()
    try:
        payload = client.list_companies()
    finally:
        client.close()
    assert payload["success"] is True
    request = fake_yclients.requests[-1]
    assert request.path == f"{API_PREFIX}/companies"
    assert request.headers["authorization"] == EXPECTED_AUTHORIZATION


def test_from_env_without_user_token_sends_single_jwt(monkeypatch):
    with FakeYClientsServer(TEST_PARTNER_TOKEN, None) as server:
        monkeypatch.setenv(PARTNER_TOKEN_ENV, TEST_PARTNER_TOKEN)
        monkeypatch.delenv(USER_TOKEN_ENV, raising=False)
        monkeypatch.setenv(API_BASE_ENV, server.base_url)
        client = YClientsClient.from_env()
        try:
            payload = client.list_companies()
        finally:
            client.close()
        assert payload["success"] is True
        assert server.requests[-1].headers["authorization"] == f"Bearer {TEST_PARTNER_TOKEN}"


def test_api_base_trailing_slash_is_stripped(fake_yclients):
    client = YClientsClient(
        partner_token=TEST_PARTNER_TOKEN,
        user_token=TEST_USER_TOKEN,
        api_base=fake_yclients.base_url + "/",
    )
    try:
        assert client.list_companies()["success"] is True
    finally:
        client.close()
    assert fake_yclients.requests[-1].path == f"{API_PREFIX}/companies"


def test_defaults_are_verified_official_values():
    assert DEFAULT_API_BASE == "https://partner-api.yclients.ru/api/v1"
    assert PARTNER_TOKEN_ENV == "YCLIENTS_PARTNER_TOKEN"
    assert USER_TOKEN_ENV == "YCLIENTS_USER_TOKEN"
    assert API_BASE_ENV == "YCLIENTS_API_BASE"
    assert ACCEPT == "application/vnd.yclients.v2+json"
    assert DEFAULT_PAGE == 1
    assert DEFAULT_COUNT == 20
    assert MAX_COUNT == 100


def test_blank_partner_token_is_rejected():
    with pytest.raises(ConfigError) as excinfo:
        YClientsClient(partner_token="   ", user_token=TEST_USER_TOKEN)
    assert "YCLIENTS_PARTNER_TOKEN" in str(excinfo.value)
