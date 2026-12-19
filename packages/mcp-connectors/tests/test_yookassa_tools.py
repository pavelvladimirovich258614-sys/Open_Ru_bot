from __future__ import annotations

import base64
import json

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
from helpers import call_tool, list_tools
from agentsfera_mcp.yookassa.client import YooKassaClient
from agentsfera_mcp.yookassa.server import build_server

ALL_TOOLS = {
    "yookassa_get_payment",
    "yookassa_get_refund",
    "yookassa_list_payments",
    "yookassa_list_refunds",
}
LIST_TOOLS = ("yookassa_list_payments", "yookassa_list_refunds")
EXPECTED_BASIC = "Basic " + base64.b64encode(f"{TEST_SHOP_ID}:{TEST_SECRET_KEY}".encode()).decode("ascii")


@pytest.fixture
def fake_yookassa():
    with FakeYooKassaServer(TEST_SHOP_ID, TEST_SECRET_KEY) as server:
        yield server


@pytest.fixture
def yookassa_server(fake_yookassa):
    client = YooKassaClient(shop_id=TEST_SHOP_ID, secret_key=TEST_SECRET_KEY, api_base=fake_yookassa.base_url)
    yield build_server(lambda: client)
    client.close()


def int_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "integer")


def str_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "string")


def enum_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if "enum" in branch)


def test_tools_are_registered_with_annotations(yookassa_server):
    tools = {tool.name: tool for tool in list_tools(yookassa_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("yookassa_")
        assert tool.description
        annotations = tool.annotations
        assert annotations.readOnlyHint is True
        assert annotations.destructiveHint is False
        assert annotations.idempotentHint is True
        assert annotations.openWorldHint is True


def test_list_tools_schema_limits(yookassa_server):
    tools = {tool.name: tool for tool in list_tools(yookassa_server)}
    for name in LIST_TOOLS:
        schema = tools[name].inputSchema
        assert schema.get("required", []) == []
        props = schema["properties"]
        assert props["limit"]["type"] == "integer"
        assert props["limit"]["minimum"] == 1
        assert props["limit"]["maximum"] == 100
        assert props["limit"]["default"] == 10
        assert str_branch(props["cursor"]) == {"maxLength": 255, "minLength": 1, "type": "string"}
        assert props["cursor"]["default"] is None
        for field in ("created_at_gte", "created_at_lte"):
            branch = str_branch(props[field])
            assert branch["minLength"] == 20
            assert branch["maxLength"] == 40
            assert branch["pattern"].startswith("^\\d{4}-\\d{2}-\\d{2}T")
            assert props[field]["default"] is None
    payments_props = tools["yookassa_list_payments"].inputSchema["properties"]
    assert enum_branch(payments_props["status"]) == {
        "enum": ["pending", "waiting_for_capture", "succeeded", "canceled"],
        "type": "string",
    }
    refunds_props = tools["yookassa_list_refunds"].inputSchema["properties"]
    assert enum_branch(refunds_props["status"]) == {
        "enum": ["pending", "succeeded", "canceled"],
        "type": "string",
    }
    assert str_branch(refunds_props["payment_id"]) == {
        "maxLength": 36,
        "minLength": 36,
        "pattern": "^[0-9A-Za-z-]+$",
        "type": "string",
    }


def test_get_tools_require_36_character_ids(yookassa_server):
    tools = {tool.name: tool for tool in list_tools(yookassa_server)}
    for name, field in (("yookassa_get_payment", "payment_id"), ("yookassa_get_refund", "refund_id")):
        schema = tools[name].inputSchema
        assert schema["required"] == [field]
        prop = schema["properties"][field]
        assert prop["type"] == "string"
        assert prop["minLength"] == 36
        assert prop["maxLength"] == 36
        assert prop["pattern"] == "^[0-9A-Za-z-]+$"


def test_get_payment_returns_compact_payment(yookassa_server, fake_yookassa):
    is_error, text = call_tool(yookassa_server, "yookassa_get_payment", {"payment_id": PAYMENT_SUCCEEDED_ID})
    assert is_error is False
    assert TEST_SECRET_KEY not in text
    assert TEST_SHOP_ID not in text
    assert json.loads(text) == {
        "id": PAYMENT_SUCCEEDED_ID,
        "status": "succeeded",
        "amount": "2500.00 RUB",
        "income_amount": "2425.00 RUB",
        "refunded_amount": "500.00 RUB",
        "paid": True,
        "test": True,
        "refundable": True,
        "description": "Оплата заказа № 72",
        "created_at": "2026-01-10T10:00:00.000Z",
        "captured_at": "2026-01-10T10:01:00.000Z",
        "receipt_registration": "succeeded",
        "payment_method": {
            "type": "bank_card",
            "title": "Bank card •••• 4444",
            "saved": False,
            "card_last4": "4444",
            "card_type": "Mir",
        },
        "metadata": {"order_id": "ORD-72"},
    }
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/payments/{PAYMENT_SUCCEEDED_ID}"
    assert request.headers["authorization"] == EXPECTED_BASIC


def test_get_payment_includes_cancellation_details(yookassa_server):
    is_error, text = call_tool(yookassa_server, "yookassa_get_payment", {"payment_id": PAYMENT_CANCELED_ID})
    assert is_error is False
    assert json.loads(text) == {
        "id": PAYMENT_CANCELED_ID,
        "status": "canceled",
        "amount": "800.00 RUB",
        "paid": False,
        "test": True,
        "created_at": "2026-01-09T09:00:00.000Z",
        "payment_method": {
            "type": "bank_card",
            "card_last4": "0002",
            "card_type": "Visa",
        },
        "cancellation_details": {"party": "payment_network", "reason": "insufficient_funds"},
    }


def test_get_refund_returns_compact_refund(yookassa_server, fake_yookassa):
    is_error, text = call_tool(yookassa_server, "yookassa_get_refund", {"refund_id": REFUND_SUCCEEDED_ID})
    assert is_error is False
    assert TEST_SECRET_KEY not in text
    assert json.loads(text) == {
        "id": REFUND_SUCCEEDED_ID,
        "payment_id": PAYMENT_SUCCEEDED_ID,
        "status": "succeeded",
        "amount": "500.00 RUB",
        "description": "Частичный возврат",
        "created_at": "2026-01-12T12:00:00.000Z",
        "receipt_registration": "succeeded",
        "metadata": {"order_id": "ORD-72"},
    }
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/refunds/{REFUND_SUCCEEDED_ID}"
    assert request.headers["authorization"] == EXPECTED_BASIC


def test_list_payments_returns_compact_page(yookassa_server, fake_yookassa):
    is_error, text = call_tool(yookassa_server, "yookassa_list_payments")
    assert is_error is False
    assert TEST_SECRET_KEY not in text
    data = json.loads(text)
    assert data["count"] == 3
    assert [item["id"] for item in data["payments"]] == [
        PAYMENT_SUCCEEDED_ID,
        PAYMENT_PENDING_ID,
        PAYMENT_CANCELED_ID,
    ]
    assert "next_cursor" not in data
    assert data["payments"][1] == {
        "id": PAYMENT_PENDING_ID,
        "status": "pending",
        "amount": "1200.00 RUB",
        "paid": False,
        "test": True,
        "refundable": False,
        "description": "Оплата заказа № 73",
        "created_at": "2026-01-11T11:00:00.000Z",
        "payment_method": {"type": "sbp", "saved": False},
    }
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/payments"
    assert request.query == {"limit": "10"}


def test_list_payments_paginates_with_cursor(yookassa_server, fake_yookassa):
    is_error, text = call_tool(yookassa_server, "yookassa_list_payments", {"limit": 1})
    assert is_error is False
    first = json.loads(text)
    assert first["count"] == 1
    assert [item["id"] for item in first["payments"]] == [PAYMENT_SUCCEEDED_ID]
    assert first["next_cursor"] == PAYMENT_PENDING_ID
    is_error, text = call_tool(
        yookassa_server,
        "yookassa_list_payments",
        {"limit": 1, "cursor": first["next_cursor"]},
    )
    assert is_error is False
    second = json.loads(text)
    assert [item["id"] for item in second["payments"]] == [PAYMENT_PENDING_ID]
    assert second["next_cursor"] == PAYMENT_CANCELED_ID
    assert fake_yookassa.requests[-1].query == {"limit": "1", "cursor": PAYMENT_PENDING_ID}


def test_list_payments_sends_status_and_created_at_filters(yookassa_server, fake_yookassa):
    is_error, text = call_tool(
        yookassa_server,
        "yookassa_list_payments",
        {
            "status": "canceled",
            "created_at_gte": "2026-01-01T00:00:00.000Z",
            "created_at_lte": "2026-01-31T23:59:59.000Z",
        },
    )
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 1
    assert data["payments"][0]["cancellation_details"] == {
        "party": "payment_network",
        "reason": "insufficient_funds",
    }
    assert fake_yookassa.requests[-1].query == {
        "status": "canceled",
        "limit": "10",
        "created_at.gte": "2026-01-01T00:00:00.000Z",
        "created_at.lte": "2026-01-31T23:59:59.000Z",
    }


def test_list_refunds_returns_compact_page(yookassa_server, fake_yookassa):
    is_error, text = call_tool(yookassa_server, "yookassa_list_refunds")
    assert is_error is False
    assert TEST_SECRET_KEY not in text
    assert json.loads(text) == {
        "count": 2,
        "refunds": [
            {
                "id": REFUND_SUCCEEDED_ID,
                "payment_id": PAYMENT_SUCCEEDED_ID,
                "status": "succeeded",
                "amount": "500.00 RUB",
                "description": "Частичный возврат",
                "created_at": "2026-01-12T12:00:00.000Z",
                "receipt_registration": "succeeded",
                "metadata": {"order_id": "ORD-72"},
            },
            {
                "id": REFUND_PENDING_ID,
                "payment_id": PAYMENT_CANCELED_ID,
                "status": "pending",
                "amount": "800.00 RUB",
                "created_at": "2026-01-13T13:00:00.000Z",
            },
        ],
    }
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/refunds"
    assert request.query == {"limit": "10"}


def test_list_refunds_sends_status_and_payment_filters(yookassa_server, fake_yookassa):
    is_error, text = call_tool(
        yookassa_server,
        "yookassa_list_refunds",
        {"status": "succeeded", "payment_id": PAYMENT_SUCCEEDED_ID, "limit": 5},
    )
    assert is_error is False
    assert [item["id"] for item in json.loads(text)["refunds"]] == [REFUND_SUCCEEDED_ID]
    assert fake_yookassa.requests[-1].query == {
        "status": "succeeded",
        "payment_id": PAYMENT_SUCCEEDED_ID,
        "limit": "5",
    }


@pytest.mark.parametrize(
    "arguments",
    [
        {"limit": 0},
        {"limit": 101},
        {"limit": "many"},
        {"status": "done"},
        {"cursor": ""},
        {"cursor": "x" * 256},
        {"created_at_gte": "2026-01-01"},
        {"created_at_lte": "not-a-date"},
        {"created_at_gte": "2026-01-01T00:00:00"},
    ],
)
def test_list_tools_reject_invalid_arguments(yookassa_server, fake_yookassa, arguments):
    for tool in LIST_TOOLS:
        is_error, text = call_tool(yookassa_server, tool, arguments)
        assert is_error is True
        assert text
    assert fake_yookassa.requests == []


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("yookassa_get_payment", {"payment_id": ""}),
        ("yookassa_get_payment", {"payment_id": "short"}),
        ("yookassa_get_payment", {"payment_id": "../../payments/../../x"}),
        ("yookassa_get_refund", {"refund_id": "short"}),
        ("yookassa_get_refund", {"refund_id": "x" * 37}),
        ("yookassa_list_refunds", {"payment_id": "short"}),
        ("yookassa_list_refunds", {"payment_id": "../payments"}),
    ],
)
def test_get_tools_reject_invalid_ids(yookassa_server, fake_yookassa, tool, arguments):
    is_error, text = call_tool(yookassa_server, tool, arguments)
    assert is_error is True
    assert text
    assert fake_yookassa.requests == []


def test_tool_surfaces_authorization_error_without_secrets(fake_yookassa):
    encoded = EXPECTED_BASIC.removeprefix("Basic ")
    fake_yookassa.override(
        "/payments",
        status=401,
        body=json.dumps(
            {
                "type": "error",
                "id": "error-1",
                "code": "invalid_credentials",
                "description": f"Invalid API key: shop {TEST_SHOP_ID}, secret {TEST_SECRET_KEY}, token {encoded}",
            },
            ensure_ascii=False,
        ),
    )
    client = YooKassaClient(shop_id=TEST_SHOP_ID, secret_key=TEST_SECRET_KEY, api_base=fake_yookassa.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "yookassa_list_payments")
    finally:
        client.close()
    assert is_error is True
    assert TEST_SECRET_KEY not in text
    assert TEST_SHOP_ID not in text
    assert encoded not in text
    assert text == (
        "YooKassa API error 401: invalid_credentials: Invalid API key: shop ***, secret ***, token *** "
        "(check YOOKASSA_SHOP_ID and YOOKASSA_SECRET_KEY: the shop ID or secret key is invalid)"
    )


def test_tool_surfaces_rate_limit_error(fake_yookassa):
    fake_yookassa.override(
        "/refunds",
        status=429,
        body=json.dumps(
            {
                "type": "error",
                "id": "error-2",
                "code": "too_many_requests",
                "description": "Too many requests",
            },
            ensure_ascii=False,
        ),
    )
    client = YooKassaClient(shop_id=TEST_SHOP_ID, secret_key=TEST_SECRET_KEY, api_base=fake_yookassa.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "yookassa_list_refunds")
    finally:
        client.close()
    assert is_error is True
    assert TEST_SECRET_KEY not in text
    assert text == (
        "YooKassa API error 429: too_many_requests: Too many requests "
        "(YooKassa rate limit exceeded; wait and retry later)"
    )


def test_missing_shop_id_fails_clearly_on_tool_call(monkeypatch, fake_yookassa):
    monkeypatch.delenv("YOOKASSA_SHOP_ID", raising=False)
    monkeypatch.delenv("YOOKASSA_SECRET_KEY", raising=False)
    monkeypatch.delenv("YOOKASSA_API_BASE", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "yookassa_get_payment", {"payment_id": PAYMENT_PENDING_ID})
    assert is_error is True
    assert "Environment variable YOOKASSA_SHOP_ID is not set" in text
    assert fake_yookassa.requests == []


def test_missing_secret_key_fails_clearly_on_tool_call(monkeypatch, fake_yookassa):
    monkeypatch.setenv("YOOKASSA_SHOP_ID", TEST_SHOP_ID)
    monkeypatch.delenv("YOOKASSA_SECRET_KEY", raising=False)
    monkeypatch.delenv("YOOKASSA_API_BASE", raising=False)
    server = build_server()
    is_error, text = call_tool(server, "yookassa_list_refunds")
    assert is_error is True
    assert "Environment variable YOOKASSA_SECRET_KEY is not set" in text
    assert fake_yookassa.requests == []


def test_default_server_reads_env_and_api_base(fake_yookassa, monkeypatch):
    monkeypatch.setenv("YOOKASSA_SHOP_ID", TEST_SHOP_ID)
    monkeypatch.setenv("YOOKASSA_SECRET_KEY", TEST_SECRET_KEY)
    monkeypatch.setenv("YOOKASSA_API_BASE", fake_yookassa.base_url)
    server = build_server()
    is_error, text = call_tool(server, "yookassa_get_refund", {"refund_id": REFUND_PENDING_ID})
    assert is_error is False
    assert json.loads(text)["id"] == REFUND_PENDING_ID
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/refunds/{REFUND_PENDING_ID}"
    assert request.headers["authorization"] == EXPECTED_BASIC
