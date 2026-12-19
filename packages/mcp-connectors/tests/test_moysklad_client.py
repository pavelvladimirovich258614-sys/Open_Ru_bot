from __future__ import annotations

import json
import socket

import pytest

from fake_moysklad import API_PREFIX, EMPLOYEE_ID, TEST_TOKEN, FakeMoySkladServer
from agentsfera_mcp.moysklad.client import (
    API_BASE_ENV,
    DEFAULT_API_BASE,
    TOKEN_ENV,
    MoySkladClient,
)
from agentsfera_mcp.runtime import USER_AGENT, ConfigError, ConnectorError


@pytest.fixture
def fake_moysklad():
    with FakeMoySkladServer(TEST_TOKEN) as server:
        yield server


def make_client(server: FakeMoySkladServer, **kwargs) -> MoySkladClient:
    return MoySkladClient(token=TEST_TOKEN, api_base=server.base_url, **kwargs)


def test_whoami_gets_context_employee_with_bearer_and_gzip(fake_moysklad):
    client = make_client(fake_moysklad)
    try:
        employee = client.whoami()
    finally:
        client.close()
    assert employee["id"] == EMPLOYEE_ID
    assert employee["name"] == "Администратор"
    assert len(fake_moysklad.requests) == 1
    request = fake_moysklad.requests[0]
    assert request.http_method == "GET"
    assert request.path == f"{API_PREFIX}/context/employee"
    assert request.query == {}
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"
    assert request.headers["accept-encoding"] == "gzip"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == USER_AGENT
    assert TEST_TOKEN not in request.path


def test_whoami_accepts_trailing_slash_in_employee_path(fake_moysklad):
    fake_moysklad.override("/context/employee", status=200, body=json.dumps({"id": EMPLOYEE_ID}))
    client = make_client(fake_moysklad)
    try:
        assert client.whoami()["id"] == EMPLOYEE_ID
    finally:
        client.close()
    assert fake_moysklad.requests[-1].path == f"{API_PREFIX}/context/employee"


def test_list_products_sends_limit_offset_and_search(fake_moysklad):
    client = make_client(fake_moysklad)
    try:
        payload = client.list_products(search="футболка", limit=2, offset=1)
    finally:
        client.close()
    assert [row["id"] for row in payload["rows"]] == ["product-3"]
    assert payload["meta"]["size"] == 2
    assert payload["meta"]["limit"] == 2
    assert payload["meta"]["offset"] == 1
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/entity/product"
    assert request.query == {"limit": "2", "offset": "1", "search": "футболка"}
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"


def test_list_products_without_search_sends_only_paging(fake_moysklad):
    client = make_client(fake_moysklad)
    try:
        payload = client.list_products(limit=2)
    finally:
        client.close()
    assert [row["id"] for row in payload["rows"]] == ["product-1", "product-2"]
    assert payload["meta"]["size"] == 3
    assert fake_moysklad.requests[-1].query == {"limit": "2", "offset": "0"}


def test_get_stock_calls_report_endpoint(fake_moysklad):
    client = make_client(fake_moysklad)
    try:
        payload = client.get_stock(limit=10)
    finally:
        client.close()
    assert payload["rows"][0]["stock"] == 120
    assert payload["rows"][0]["inTransit"] == 40
    assert payload["rows"][0]["stockDays"] == 12
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/report/stock/all"
    assert request.query == {"limit": "10", "offset": "0"}
    assert request.headers["accept-encoding"] == "gzip"


def test_list_counterparties_calls_entity_endpoint_with_search(fake_moysklad):
    client = make_client(fake_moysklad)
    try:
        payload = client.list_counterparties(search="ромашка")
    finally:
        client.close()
    assert [row["id"] for row in payload["rows"]] == ["counterparty-1"]
    assert payload["meta"]["size"] == 1
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/entity/counterparty"
    assert request.query == {"limit": "20", "offset": "0", "search": "ромашка"}


def test_authorization_error_is_actionable_and_redacts_token(fake_moysklad):
    fake_moysklad.override(
        "/context/employee",
        status=401,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error": f"Ошибка аутентификации: неверный токен {TEST_TOKEN}",
                        "code": 1056,
                        "moreInfo": "https://dev.moysklad.ru/doc/api/remap/1.2/#/errors/1056",
                    }
                ]
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_moysklad)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.whoami()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "MoySklad API error 401: [1056] Ошибка аутентификации: неверный токен *** "
        "(check MOYSKLAD_TOKEN: the token is invalid, revoked or the employee is blocked)"
    )
    assert TEST_TOKEN not in message


def test_rate_limit_error_has_hint(fake_moysklad):
    fake_moysklad.override(
        "/entity/product",
        status=429,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error": "Превышен лимит запросов",
                        "code": 1049,
                        "moreInfo": "https://dev.moysklad.ru/doc/api/remap/1.2/#/errors/1049",
                    }
                ]
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_moysklad)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_products()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "MoySklad API error 429: [1049] Превышен лимит запросов "
        "(MoySklad rate limit exceeded; wait and retry later)"
    )


def test_invalid_parameters_error_joins_multiple_errors(fake_moysklad):
    fake_moysklad.override(
        "/report/stock/all",
        status=412,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error": "Один или несколько параметров запроса указаны неверно",
                        "code": 3000,
                        "moreInfo": "https://dev.moysklad.ru/doc/api/remap/1.2/",
                    },
                    {"error": "Поле 'name' не заполнено", "code": 3001},
                ]
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_moysklad)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_stock()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "MoySklad API error 412: [3000] Один или несколько параметров запроса указаны неверно; "
        "[3001] Поле 'name' не заполнено "
        "(one or more request parameters are invalid: check the tool arguments)"
    )


def test_error_without_code_is_reported(fake_moysklad):
    fake_moysklad.override(
        "/entity/counterparty",
        status=400,
        body=json.dumps({"errors": [{"error": "Некорректный запрос"}]}, ensure_ascii=False),
    )
    client = make_client(fake_moysklad)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_counterparties()
    finally:
        client.close()
    assert str(excinfo.value) == "MoySklad API error 400: Некорректный запрос (check the request parameters)"


def test_missing_accept_encoding_response_415_has_hint(fake_moysklad):
    fake_moysklad.override("/context/employee", status=415, body="")
    client = make_client(fake_moysklad)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.whoami()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "MoySklad API error 415: unexpected non-JSON response (Unsupported Media Type) "
        "(MoySklad requires Accept-Encoding: gzip; the connector sends it, so check any proxy in front of the API)"
    )


def test_non_json_server_error_is_actionable(fake_moysklad):
    fake_moysklad.override("/context/employee", status=502, body="<html>Bad Gateway</html>")
    client = make_client(fake_moysklad)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.whoami()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "MoySklad API error 502: unexpected non-JSON response (Bad Gateway) (MoySklad service error; retry later)"
    )
    assert TEST_TOKEN not in message


def test_non_json_success_response_is_reported(fake_moysklad):
    fake_moysklad.override("/context/employee", status=200, body="<html>OK</html>")
    client = make_client(fake_moysklad)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.whoami()
    finally:
        client.close()
    assert str(excinfo.value) == "MoySklad API error 200: unexpected non-JSON response (OK)"


def test_non_object_success_response_is_reported(fake_moysklad):
    fake_moysklad.override("/context/employee", status=200, body="[]")
    client = make_client(fake_moysklad)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.whoami()
    finally:
        client.close()
    assert str(excinfo.value) == "MoySklad API error 200: unexpected response without a JSON object (OK)"


@pytest.mark.parametrize(
    ("path", "body", "call", "expected"),
    [
        (
            "/context/employee",
            {"name": "no id"},
            lambda client: client.whoami(),
            "MoySklad API returned an unexpected /context/employee response",
        ),
        (
            "/entity/product",
            {"rows": "nope", "meta": {}},
            lambda client: client.list_products(),
            "MoySklad API returned an unexpected /entity/product response",
        ),
        (
            "/entity/product",
            {"rows": [], "meta": "nope"},
            lambda client: client.list_products(),
            "MoySklad API returned an unexpected /entity/product response",
        ),
        (
            "/entity/product",
            {"rows": [{"id": "product-1"}, "not-a-dict"], "meta": {}},
            lambda client: client.list_products(),
            "MoySklad API returned an unexpected /entity/product response",
        ),
        (
            "/report/stock/all",
            {"meta": {}},
            lambda client: client.get_stock(),
            "MoySklad API returned an unexpected /report/stock/all response",
        ),
        (
            "/entity/counterparty",
            {"rows": {}, "meta": {}},
            lambda client: client.list_counterparties(),
            "MoySklad API returned an unexpected /entity/counterparty response",
        ),
    ],
)
def test_unexpected_result_shapes_are_reported(fake_moysklad, path, body, call, expected):
    fake_moysklad.override(path, status=200, body=json.dumps(body, ensure_ascii=False))
    client = make_client(fake_moysklad)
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
    api_base = f"http://127.0.0.1:{port}/api/remap/1.2"
    client = MoySkladClient(token=TEST_TOKEN, api_base=api_base)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.whoami()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert f"Could not connect to MoySklad API at {api_base} while calling /context/employee" in message


def test_from_env_requires_token(monkeypatch):
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        MoySkladClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable MOYSKLAD_TOKEN is not set" in message
    assert "access token" in message


def test_from_env_uses_token_and_api_base_override(fake_moysklad, monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    monkeypatch.setenv(API_BASE_ENV, fake_moysklad.base_url)
    client = MoySkladClient.from_env()
    try:
        employee = client.whoami()
    finally:
        client.close()
    assert employee["id"] == EMPLOYEE_ID
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/context/employee"
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"


def test_api_base_trailing_slash_is_stripped(fake_moysklad):
    client = MoySkladClient(token=TEST_TOKEN, api_base=fake_moysklad.base_url + "/")
    try:
        assert client.whoami()["id"] == EMPLOYEE_ID
    finally:
        client.close()
    assert fake_moysklad.requests[-1].path == f"{API_PREFIX}/context/employee"


def test_defaults_are_verified_official_values():
    assert DEFAULT_API_BASE == "https://api.moysklad.ru/api/remap/1.2"
    assert TOKEN_ENV == "MOYSKLAD_TOKEN"
    assert API_BASE_ENV == "MOYSKLAD_API_BASE"


def test_blank_token_is_rejected():
    with pytest.raises(ConfigError) as excinfo:
        MoySkladClient(token="   ")
    assert "MOYSKLAD_TOKEN" in str(excinfo.value)
