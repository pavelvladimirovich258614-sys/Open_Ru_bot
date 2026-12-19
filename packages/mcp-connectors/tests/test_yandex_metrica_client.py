from __future__ import annotations

import json
import socket

import pytest

from fake_yandex_metrica import (
    COUNTER_ID,
    SECOND_COUNTER_ID,
    TEST_TOKEN,
    FakeYandexMetricaServer,
)
from agentsfera_mcp.runtime import USER_AGENT, ConfigError, ConnectorError
from agentsfera_mcp.yandex_metrica.client import (
    API_BASE_ENV,
    DEFAULT_API_BASE,
    DEFAULT_DATE1,
    DEFAULT_DATE2,
    TOKEN_ENV,
    YandexMetricaClient,
    counter_path,
    goals_path,
)


@pytest.fixture
def fake_metrica():
    with FakeYandexMetricaServer(TEST_TOKEN) as server:
        yield server


def make_client(server: FakeYandexMetricaServer, **kwargs) -> YandexMetricaClient:
    return YandexMetricaClient(token=TEST_TOKEN, api_base=server.base_url, **kwargs)


def test_get_counter_calls_management_endpoint_with_oauth_header(fake_metrica):
    client = make_client(fake_metrica)
    try:
        payload = client.get_counter(COUNTER_ID)
    finally:
        client.close()
    assert payload["counter"]["id"] == COUNTER_ID
    assert payload["counter"]["name"] == "Сайт агентства"
    assert len(fake_metrica.requests) == 1
    request = fake_metrica.requests[0]
    assert request.http_method == "GET"
    assert request.path == f"/management/v1/counter/{COUNTER_ID}"
    assert request.query == {}
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == USER_AGENT
    assert TEST_TOKEN not in request.raw_query


def test_list_counters_sends_per_page_and_encodes_search(fake_metrica):
    client = make_client(fake_metrica)
    try:
        payload = client.list_counters(search="магазин", limit=10)
    finally:
        client.close()
    assert [counter["id"] for counter in payload["counters"]] == [SECOND_COUNTER_ID]
    assert payload["rows"] == 1
    request = fake_metrica.requests[-1]
    assert request.path == "/management/v1/counters"
    assert request.query == {"per_page": "10", "search_string": "магазин"}
    assert request.raw_query.isascii()
    assert "%D0" in request.raw_query.upper()
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_list_counters_without_search_sends_only_per_page(fake_metrica):
    client = make_client(fake_metrica)
    try:
        payload = client.list_counters()
    finally:
        client.close()
    assert [counter["id"] for counter in payload["counters"]] == [COUNTER_ID, SECOND_COUNTER_ID]
    assert payload["rows"] == 2
    assert fake_metrica.requests[-1].query == {"per_page": "20"}


def test_list_goals_calls_counter_goals_endpoint(fake_metrica):
    client = make_client(fake_metrica)
    try:
        payload = client.list_goals(COUNTER_ID)
    finally:
        client.close()
    assert [goal["id"] for goal in payload["goals"]] == [1001, 1002, 1003]
    request = fake_metrica.requests[-1]
    assert request.path == f"/management/v1/counter/{COUNTER_ID}/goals"
    assert request.query == {}
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_get_stats_sends_ids_metrics_dates_dimensions_limit_and_filters(fake_metrica):
    client = make_client(fake_metrica)
    try:
        payload = client.get_stats(
            counter_id=COUNTER_ID,
            metrics="ym:s:visits,ym:s:users",
            date1="2026-12-01",
            date2="2026-12-07",
            dimensions="ym:s:trafficSource",
            limit=10,
            filters="ym:s:trafficSource=='organic'",
        )
    finally:
        client.close()
    assert payload["total_rows"] == 2
    assert len(payload["data"]) == 2
    assert payload["data"][0]["metrics"] == [800, 801]
    assert payload["query"]["date1"] == "2026-12-01"
    assert payload["query"]["date2"] == "2026-12-07"
    request = fake_metrica.requests[-1]
    assert request.path == "/stat/v1/data"
    assert request.query == {
        "ids": str(COUNTER_ID),
        "metrics": "ym:s:visits,ym:s:users",
        "date1": "2026-12-01",
        "date2": "2026-12-07",
        "limit": "10",
        "dimensions": "ym:s:trafficSource",
        "filters": "ym:s:trafficSource=='organic'",
    }
    assert request.raw_query.isascii()
    assert " " not in request.raw_query
    assert TEST_TOKEN not in request.raw_query


def test_get_stats_defaults_dates_and_omits_optional_params(fake_metrica):
    client = make_client(fake_metrica)
    try:
        payload = client.get_stats(counter_id=COUNTER_ID, metrics="ym:s:visits")
    finally:
        client.close()
    assert payload["query"]["date1"] == "6daysAgo"
    assert payload["query"]["date2"] == "today"
    request = fake_metrica.requests[-1]
    assert request.query == {
        "ids": str(COUNTER_ID),
        "metrics": "ym:s:visits",
        "date1": "6daysAgo",
        "date2": "today",
        "limit": "20",
    }
    assert "dimensions" not in request.query
    assert "filters" not in request.query
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_authorization_error_is_actionable_and_redacts_token(fake_metrica):
    fake_metrica.override(
        counter_path(COUNTER_ID),
        status=401,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error_type": "unauthorized",
                        "message": f"Неавторизованный пользователь: токен {TEST_TOKEN}",
                    }
                ],
                "code": 401,
                "message": "Неавторизованный пользователь",
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_metrica)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_counter(COUNTER_ID)
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "Yandex Metrica API error 401: [unauthorized] Неавторизованный пользователь: токен *** "
        "(check YANDEX_METRICA_TOKEN: the OAuth token is missing, expired or invalid)"
    )
    assert TEST_TOKEN not in message


def test_forbidden_error_has_hint(fake_metrica):
    fake_metrica.override(
        "/management/v1/counters",
        status=403,
        body=json.dumps(
            {
                "errors": [{"error_type": "access_denied", "message": "Доступ запрещен"}],
                "code": 403,
                "message": "Доступ запрещен",
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_metrica)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_counters()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "Yandex Metrica API error 403: [access_denied] Доступ запрещен "
        "(the token has no access to this counter or the OAuth app lacks the metrika:read scope)"
    )


def test_quota_error_has_hint(fake_metrica):
    fake_metrica.override(
        "/stat/v1/data",
        status=429,
        body=json.dumps(
            {
                "errors": [
                    {
                        "error_type": "quota_requests_by_uid",
                        "message": "Превышен лимит количества запросов к API в сутки для пользователя",
                    }
                ],
                "code": 429,
                "message": "Превышен лимит",
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_metrica)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_stats(counter_id=COUNTER_ID, metrics="ym:s:visits")
    finally:
        client.close()
    assert str(excinfo.value) == (
        "Yandex Metrica API error 429: [quota_requests_by_uid] Превышен лимит количества запросов к API в сутки для пользователя "
        "(Yandex Metrica API quota exceeded; wait and retry later)"
    )


def test_invalid_parameter_error_joins_multiple_errors(fake_metrica):
    fake_metrica.override(
        "/stat/v1/data",
        status=400,
        body=json.dumps(
            {
                "errors": [
                    {"error_type": "invalid_parameter", "message": "Неверно задан параметр metrics", "location": "metrics"},
                    {"error_type": "missing_parameter", "message": "Не указан параметр ids", "location": "ids"},
                ],
                "code": 400,
                "message": "Неверно задан параметр",
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_metrica)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_stats(counter_id=COUNTER_ID, metrics="ym:s:visits")
    finally:
        client.close()
    assert str(excinfo.value) == (
        "Yandex Metrica API error 400: [invalid_parameter] Неверно задан параметр metrics; "
        "[missing_parameter] Не указан параметр ids "
        "(check the query parameters: counter_id, metrics, dimensions, date1, date2, limit and filters)"
    )


def test_error_without_errors_array_uses_top_level_message(fake_metrica):
    fake_metrica.override(
        "/management/v1/counters",
        status=400,
        body=json.dumps({"code": 400, "message": "Invalid parameter: search_string"}),
    )
    client = make_client(fake_metrica)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_counters()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "Yandex Metrica API error 400: Invalid parameter: search_string "
        "(check the query parameters: counter_id, metrics, dimensions, date1, date2, limit and filters)"
    )


def test_non_json_server_error_is_actionable(fake_metrica):
    fake_metrica.override("/management/v1/counters", status=502, body="<html>Bad Gateway</html>")
    client = make_client(fake_metrica)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_counters()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "Yandex Metrica API error 502: unexpected non-JSON response (Bad Gateway) "
        "(Yandex Metrica service error; retry later)"
    )
    assert TEST_TOKEN not in message


def test_non_json_success_response_is_reported(fake_metrica):
    fake_metrica.override("/management/v1/counters", status=200, body="<html>OK</html>")
    client = make_client(fake_metrica)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_counters()
    finally:
        client.close()
    assert str(excinfo.value) == "Yandex Metrica API error 200: unexpected non-JSON response (OK)"


def test_non_object_success_response_is_reported(fake_metrica):
    fake_metrica.override("/management/v1/counters", status=200, body="[]")
    client = make_client(fake_metrica)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_counters()
    finally:
        client.close()
    assert str(excinfo.value) == "Yandex Metrica API error 200: unexpected response without a JSON object (OK)"


@pytest.mark.parametrize(
    ("path", "body", "call", "expected"),
    [
        (
            counter_path(COUNTER_ID),
            {"counter": []},
            lambda client: client.get_counter(COUNTER_ID),
            f"Yandex Metrica API returned an unexpected {counter_path(COUNTER_ID)} response",
        ),
        (
            goals_path(COUNTER_ID),
            {"goals": "nope"},
            lambda client: client.list_goals(COUNTER_ID),
            f"Yandex Metrica API returned an unexpected {goals_path(COUNTER_ID)} response",
        ),
        (
            goals_path(COUNTER_ID),
            {"goals": [{"id": 1}, "not-a-dict"]},
            lambda client: client.list_goals(COUNTER_ID),
            f"Yandex Metrica API returned an unexpected {goals_path(COUNTER_ID)} response",
        ),
        (
            "/management/v1/counters",
            {"counters": [{"id": 1}, "not-a-dict"]},
            lambda client: client.list_counters(),
            "Yandex Metrica API returned an unexpected /management/v1/counters response",
        ),
        (
            "/stat/v1/data",
            {"data": "nope"},
            lambda client: client.get_stats(counter_id=COUNTER_ID, metrics="ym:s:visits"),
            "Yandex Metrica API returned an unexpected /stat/v1/data response",
        ),
        (
            "/stat/v1/data",
            {"data": [{"dimensions": [], "metrics": "nope"}]},
            lambda client: client.get_stats(counter_id=COUNTER_ID, metrics="ym:s:visits"),
            "Yandex Metrica API returned an unexpected /stat/v1/data response",
        ),
        (
            "/stat/v1/data",
            {"data": [{"dimensions": "nope", "metrics": []}]},
            lambda client: client.get_stats(counter_id=COUNTER_ID, metrics="ym:s:visits"),
            "Yandex Metrica API returned an unexpected /stat/v1/data response",
        ),
    ],
)
def test_unexpected_result_shapes_are_reported(fake_metrica, path, body, call, expected):
    fake_metrica.override(path, status=200, body=json.dumps(body, ensure_ascii=False))
    client = make_client(fake_metrica)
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
    api_base = f"http://127.0.0.1:{port}"
    client = YandexMetricaClient(token=TEST_TOKEN, api_base=api_base)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_counters()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert f"Could not connect to Yandex Metrica API at {api_base} while calling /management/v1/counters" in message


def test_from_env_requires_token(monkeypatch):
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        YandexMetricaClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable YANDEX_METRICA_TOKEN is not set" in message
    assert "metrika:read" in message


def test_from_env_uses_token_and_api_base_override(fake_metrica, monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    monkeypatch.setenv(API_BASE_ENV, fake_metrica.base_url)
    client = YandexMetricaClient.from_env()
    try:
        payload = client.list_counters()
    finally:
        client.close()
    assert payload["rows"] == 2
    request = fake_metrica.requests[-1]
    assert request.path == "/management/v1/counters"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_api_base_trailing_slash_is_stripped(fake_metrica):
    client = YandexMetricaClient(token=TEST_TOKEN, api_base=fake_metrica.base_url + "/")
    try:
        assert client.get_counter(COUNTER_ID)["counter"]["id"] == COUNTER_ID
    finally:
        client.close()
    assert fake_metrica.requests[-1].path == f"/management/v1/counter/{COUNTER_ID}"


def test_defaults_are_verified_official_values():
    assert DEFAULT_API_BASE == "https://api-metrika.yandex.net"
    assert TOKEN_ENV == "YANDEX_METRICA_TOKEN"
    assert API_BASE_ENV == "YANDEX_METRICA_API_BASE"
    assert DEFAULT_DATE1 == "6daysAgo"
    assert DEFAULT_DATE2 == "today"


def test_blank_token_is_rejected():
    with pytest.raises(ConfigError) as excinfo:
        YandexMetricaClient(token="   ")
    assert "YANDEX_METRICA_TOKEN" in str(excinfo.value)
