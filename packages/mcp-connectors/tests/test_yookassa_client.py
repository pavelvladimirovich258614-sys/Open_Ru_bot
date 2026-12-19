from __future__ import annotations

import base64
import json
import socket

import pytest

from fake_yookassa import (
    API_PREFIX,
    PAYMENT_CANCELED_ID,
    PAYMENT_PENDING_ID,
    PAYMENT_SUCCEEDED_ID,
    REFUND_PENDING_ID,
    REFUND_SUCCEEDED_ID,
    TEST_SECRET_KEY,
    TEST_SHOP_ID,
    FakeYooKassaServer,
)
from agentsfera_mcp.runtime import USER_AGENT, ConfigError, ConnectorError
from agentsfera_mcp.yookassa.client import (
    API_BASE_ENV,
    DEFAULT_API_BASE,
    DEFAULT_LIST_LIMIT,
    MAX_LIST_LIMIT,
    SECRET_KEY_ENV,
    SHOP_ID_ENV,
    YooKassaClient,
)

EXPECTED_BASIC = "Basic " + base64.b64encode(f"{TEST_SHOP_ID}:{TEST_SECRET_KEY}".encode()).decode("ascii")
UNKNOWN_ID = "7a1b2c3d-4e5f-4a6b-8c7d-888888888888"


@pytest.fixture
def fake_yookassa():
    with FakeYooKassaServer(TEST_SHOP_ID, TEST_SECRET_KEY) as server:
        yield server


def make_client(server: FakeYooKassaServer, **kwargs) -> YooKassaClient:
    return YooKassaClient(shop_id=TEST_SHOP_ID, secret_key=TEST_SECRET_KEY, api_base=server.base_url, **kwargs)


def error_body(code: str, description: str, **extra: object) -> str:
    payload: dict[str, object] = {"type": "error", "id": "error-1", "code": code, "description": description}
    payload.update(extra)
    return json.dumps(payload, ensure_ascii=False)


def test_get_payment_sends_basic_auth_and_returns_object(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        payment = client.get_payment(PAYMENT_SUCCEEDED_ID)
    finally:
        client.close()
    assert payment["id"] == PAYMENT_SUCCEEDED_ID
    assert payment["status"] == "succeeded"
    assert fake_yookassa.authorization == EXPECTED_BASIC
    assert len(fake_yookassa.requests) == 1
    request = fake_yookassa.requests[0]
    assert request.http_method == "GET"
    assert request.path == f"{API_PREFIX}/payments/{PAYMENT_SUCCEEDED_ID}"
    assert request.query == {}
    assert request.headers["authorization"] == EXPECTED_BASIC
    assert request.headers["user-agent"] == USER_AGENT
    assert request.headers["accept"] == "application/json"
    assert TEST_SECRET_KEY not in request.path
    assert TEST_SHOP_ID not in request.path


def test_get_refund_calls_refund_path(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        refund = client.get_refund(REFUND_SUCCEEDED_ID)
    finally:
        client.close()
    assert refund["id"] == REFUND_SUCCEEDED_ID
    assert refund["payment_id"] == PAYMENT_SUCCEEDED_ID
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/refunds/{REFUND_SUCCEEDED_ID}"
    assert request.query == {}
    assert request.headers["authorization"] == EXPECTED_BASIC


def test_list_payments_defaults_send_limit_only(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        payload = client.list_payments()
    finally:
        client.close()
    assert payload["type"] == "list"
    assert [item["id"] for item in payload["items"]] == [
        PAYMENT_SUCCEEDED_ID,
        PAYMENT_PENDING_ID,
        PAYMENT_CANCELED_ID,
    ]
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/payments"
    assert request.query == {"limit": "10"}


def test_list_payments_sends_status_filter(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        payload = client.list_payments(status="canceled", limit=5)
    finally:
        client.close()
    assert [item["id"] for item in payload["items"]] == [PAYMENT_CANCELED_ID]
    assert "next_cursor" not in payload
    assert fake_yookassa.requests[-1].query == {"status": "canceled", "limit": "5"}


def test_list_payments_sends_created_at_and_cursor(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        payload = client.list_payments(
            limit=1,
            cursor=PAYMENT_PENDING_ID,
            created_at_gte="2026-01-09T00:00:00.000Z",
            created_at_lte="2026-01-31T23:59:59.000Z",
        )
    finally:
        client.close()
    assert [item["id"] for item in payload["items"]] == [PAYMENT_PENDING_ID]
    assert payload["next_cursor"] == PAYMENT_CANCELED_ID
    assert fake_yookassa.requests[-1].query == {
        "limit": "1",
        "cursor": PAYMENT_PENDING_ID,
        "created_at.gte": "2026-01-09T00:00:00.000Z",
        "created_at.lte": "2026-01-31T23:59:59.000Z",
    }


def test_list_payments_paginates_with_next_cursor(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        first = client.list_payments(limit=1)
        second = client.list_payments(limit=1, cursor=first["next_cursor"])
        third = client.list_payments(limit=1, cursor=second["next_cursor"])
    finally:
        client.close()
    assert [item["id"] for item in first["items"]] == [PAYMENT_SUCCEEDED_ID]
    assert first["next_cursor"] == PAYMENT_PENDING_ID
    assert [item["id"] for item in second["items"]] == [PAYMENT_PENDING_ID]
    assert second["next_cursor"] == PAYMENT_CANCELED_ID
    assert [item["id"] for item in third["items"]] == [PAYMENT_CANCELED_ID]
    assert "next_cursor" not in third


def test_list_refunds_defaults_send_limit_only(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        payload = client.list_refunds()
    finally:
        client.close()
    assert payload["type"] == "list"
    assert [item["id"] for item in payload["items"]] == [REFUND_SUCCEEDED_ID, REFUND_PENDING_ID]
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/refunds"
    assert request.query == {"limit": "10"}


def test_list_refunds_sends_status_payment_and_date_filters(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        payload = client.list_refunds(
            status="succeeded",
            payment_id=PAYMENT_SUCCEEDED_ID,
            limit=5,
            created_at_gte="2026-01-01T00:00:00.000Z",
            created_at_lte="2026-01-31T23:59:59.000Z",
        )
    finally:
        client.close()
    assert [item["id"] for item in payload["items"]] == [REFUND_SUCCEEDED_ID]
    assert fake_yookassa.requests[-1].query == {
        "status": "succeeded",
        "payment_id": PAYMENT_SUCCEEDED_ID,
        "limit": "5",
        "created_at.gte": "2026-01-01T00:00:00.000Z",
        "created_at.lte": "2026-01-31T23:59:59.000Z",
    }


def test_authorization_error_is_actionable_and_redacts_credentials(fake_yookassa):
    encoded = EXPECTED_BASIC.removeprefix("Basic ")
    fake_yookassa.override(
        "/payments",
        status=401,
        body=error_body(
            "invalid_credentials",
            f"Invalid API key: shop {TEST_SHOP_ID}, secret {TEST_SECRET_KEY}, token {encoded}",
        ),
    )
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_payments()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "YooKassa API error 401: invalid_credentials: Invalid API key: shop ***, secret ***, token *** "
        "(check YOOKASSA_SHOP_ID and YOOKASSA_SECRET_KEY: the shop ID or secret key is invalid)"
    )
    assert TEST_SECRET_KEY not in message
    assert TEST_SHOP_ID not in message
    assert encoded not in message


def test_forbidden_error_has_hint(fake_yookassa):
    fake_yookassa.override(
        f"/payments/{PAYMENT_PENDING_ID}",
        status=403,
        body=error_body("forbidden", "Недостаточно прав для совершения операции"),
    )
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_payment(PAYMENT_PENDING_ID)
    finally:
        client.close()
    assert str(excinfo.value) == (
        "YooKassa API error 403: forbidden: Недостаточно прав для совершения операции "
        "(the secret key lacks permission for this operation in YooKassa)"
    )


def test_not_found_error_is_actionable(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_refund(UNKNOWN_ID)
    finally:
        client.close()
    assert str(excinfo.value) == (
        f"YooKassa API error 404: not_found: Refund with id {UNKNOWN_ID} not found "
        "(check the object id and YOOKASSA_API_BASE: the object was not found in this shop)"
    )


def test_rate_limit_error_has_hint(fake_yookassa):
    fake_yookassa.override(
        "/payments",
        status=429,
        body=error_body("too_many_requests", "Too many requests", retry_after=1800),
    )
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_payments()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "YooKassa API error 429: too_many_requests: Too many requests "
        "(YooKassa rate limit exceeded; wait and retry later)"
    )


def test_invalid_request_error_includes_parameter(fake_yookassa):
    fake_yookassa.override(
        "/payments",
        status=400,
        body=error_body("invalid_request", "Invalid status value", parameter="status"),
    )
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_payments(status="bogus")
    finally:
        client.close()
    assert str(excinfo.value) == (
        "YooKassa API error 400: invalid_request: Invalid status value (parameter: status) "
        "(check the request parameters)"
    )


def test_error_without_description_uses_code(fake_yookassa):
    fake_yookassa.override(
        "/payments",
        status=400,
        body=json.dumps({"type": "error", "code": "invalid_request"}),
    )
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_payments()
    finally:
        client.close()
    assert str(excinfo.value) == "YooKassa API error 400: invalid_request (check the request parameters)"


def test_non_json_server_error_is_actionable(fake_yookassa):
    fake_yookassa.override(
        f"/payments/{PAYMENT_SUCCEEDED_ID}",
        status=502,
        body="<html>Bad Gateway</html>",
    )
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_payment(PAYMENT_SUCCEEDED_ID)
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "YooKassa API error 502: unexpected non-JSON response (Bad Gateway) "
        "(YooKassa service error; retry later)"
    )
    assert TEST_SECRET_KEY not in message
    assert TEST_SHOP_ID not in message


def test_non_json_success_response_is_reported(fake_yookassa):
    fake_yookassa.override(f"/payments/{PAYMENT_SUCCEEDED_ID}", status=200, body="<html>OK</html>")
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_payment(PAYMENT_SUCCEEDED_ID)
    finally:
        client.close()
    assert str(excinfo.value) == "YooKassa API error 200: unexpected non-JSON response (OK)"


def test_non_object_success_response_is_reported(fake_yookassa):
    fake_yookassa.override(f"/payments/{PAYMENT_SUCCEEDED_ID}", status=200, body="[]")
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_payment(PAYMENT_SUCCEEDED_ID)
    finally:
        client.close()
    assert str(excinfo.value) == "YooKassa API error 200: unexpected response without a JSON object (OK)"


@pytest.mark.parametrize(
    ("path", "body", "call", "expected"),
    [
        (
            "/payments",
            {"type": "list", "items": "nope"},
            lambda client: client.list_payments(),
            "YooKassa API returned an unexpected /payments response",
        ),
        (
            "/payments",
            {"type": "error", "items": []},
            lambda client: client.list_payments(),
            "YooKassa API returned an unexpected /payments response",
        ),
        (
            "/payments",
            {"type": "list", "items": [{"id": PAYMENT_PENDING_ID}, "not-a-dict"]},
            lambda client: client.list_payments(),
            "YooKassa API returned an unexpected /payments response",
        ),
        (
            "/refunds",
            {"type": "list"},
            lambda client: client.list_refunds(),
            "YooKassa API returned an unexpected /refunds response",
        ),
        (
            f"/payments/{PAYMENT_PENDING_ID}",
            {"status": "succeeded"},
            lambda client: client.get_payment(PAYMENT_PENDING_ID),
            f"YooKassa API returned an unexpected /payments/{PAYMENT_PENDING_ID} response",
        ),
        (
            f"/refunds/{REFUND_PENDING_ID}",
            {},
            lambda client: client.get_refund(REFUND_PENDING_ID),
            f"YooKassa API returned an unexpected /refunds/{REFUND_PENDING_ID} response",
        ),
    ],
)
def test_unexpected_result_shapes_are_reported(fake_yookassa, path, body, call, expected):
    fake_yookassa.override(path, status=200, body=json.dumps(body, ensure_ascii=False))
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            call(client)
    finally:
        client.close()
    assert str(excinfo.value) == expected


def test_invalid_object_ids_are_rejected_before_any_request(fake_yookassa):
    client = make_client(fake_yookassa)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_payment("../../payments")
        assert str(excinfo.value) == "payment_id must be a 36-character YooKassa object id"
        with pytest.raises(ConnectorError) as excinfo:
            client.get_refund("short")
        assert str(excinfo.value) == "refund_id must be a 36-character YooKassa object id"
        with pytest.raises(ConnectorError) as excinfo:
            client.list_refunds(payment_id="short")
        assert str(excinfo.value) == "payment_id must be a 36-character YooKassa object id"
    finally:
        client.close()
    assert fake_yookassa.requests == []


def test_network_error_on_refused_connection_redacts_credentials():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    api_base = f"http://127.0.0.1:{port}/v3"
    client = YooKassaClient(shop_id=TEST_SHOP_ID, secret_key=TEST_SECRET_KEY, api_base=api_base)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_payment(PAYMENT_SUCCEEDED_ID)
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_SECRET_KEY not in message
    assert TEST_SHOP_ID not in message
    assert (
        f"Could not connect to YooKassa API at {api_base} while calling /payments/{PAYMENT_SUCCEEDED_ID}"
        in message
    )


def test_from_env_requires_shop_id_and_secret_key(monkeypatch):
    monkeypatch.delenv(SHOP_ID_ENV, raising=False)
    monkeypatch.delenv(SECRET_KEY_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        YooKassaClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable YOOKASSA_SHOP_ID is not set" in message
    assert "shopId" in message
    monkeypatch.setenv(SHOP_ID_ENV, TEST_SHOP_ID)
    monkeypatch.delenv(SECRET_KEY_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        YooKassaClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable YOOKASSA_SECRET_KEY is not set" in message
    assert "secret key" in message


def test_from_env_uses_credentials_and_api_base_override(fake_yookassa, monkeypatch):
    monkeypatch.setenv(SHOP_ID_ENV, TEST_SHOP_ID)
    monkeypatch.setenv(SECRET_KEY_ENV, TEST_SECRET_KEY)
    monkeypatch.setenv(API_BASE_ENV, fake_yookassa.base_url)
    client = YooKassaClient.from_env()
    try:
        payment = client.get_payment(PAYMENT_SUCCEEDED_ID)
    finally:
        client.close()
    assert payment["id"] == PAYMENT_SUCCEEDED_ID
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/payments/{PAYMENT_SUCCEEDED_ID}"
    assert request.headers["authorization"] == EXPECTED_BASIC


def test_api_base_trailing_slash_is_stripped(fake_yookassa):
    client = YooKassaClient(
        shop_id=TEST_SHOP_ID,
        secret_key=TEST_SECRET_KEY,
        api_base=fake_yookassa.base_url + "/",
    )
    try:
        assert client.get_payment(PAYMENT_SUCCEEDED_ID)["id"] == PAYMENT_SUCCEEDED_ID
    finally:
        client.close()
    assert fake_yookassa.requests[-1].path == f"{API_PREFIX}/payments/{PAYMENT_SUCCEEDED_ID}"


def test_defaults_are_verified_official_values():
    assert DEFAULT_API_BASE == "https://api.yookassa.ru/v3"
    assert SHOP_ID_ENV == "YOOKASSA_SHOP_ID"
    assert SECRET_KEY_ENV == "YOOKASSA_SECRET_KEY"
    assert API_BASE_ENV == "YOOKASSA_API_BASE"
    assert DEFAULT_LIST_LIMIT == 10
    assert MAX_LIST_LIMIT == 100


def test_blank_credentials_are_rejected():
    with pytest.raises(ConfigError) as excinfo:
        YooKassaClient(shop_id="   ", secret_key=TEST_SECRET_KEY)
    assert "YOOKASSA_SHOP_ID" in str(excinfo.value)
    with pytest.raises(ConfigError) as excinfo:
        YooKassaClient(shop_id=TEST_SHOP_ID, secret_key="   ")
    assert "YOOKASSA_SECRET_KEY" in str(excinfo.value)
