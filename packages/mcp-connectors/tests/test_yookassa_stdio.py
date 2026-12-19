from __future__ import annotations

import asyncio
import importlib
import sys

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from fake_yookassa import (
    API_PREFIX,
    PAYMENT_SUCCEEDED_ID,
    TEST_SECRET_KEY,
    TEST_SHOP_ID,
    FakeYooKassaServer,
)
from helpers import SRC_DIR

EXPECTED_TOOLS = [
    "yookassa_get_payment",
    "yookassa_get_refund",
    "yookassa_list_payments",
    "yookassa_list_refunds",
]


@pytest.fixture
def fake_yookassa():
    with FakeYooKassaServer(TEST_SHOP_ID, TEST_SECRET_KEY) as server:
        yield server


def test_main_runs_stdio_without_banner(monkeypatch):
    entry = importlib.import_module("agentsfera_mcp.yookassa.__main__")
    calls = []
    monkeypatch.setattr(entry.mcp, "run", lambda **kwargs: calls.append(kwargs))
    entry.main()
    assert calls == [{"transport": "stdio", "show_banner": False}]


def test_python_module_starts_over_stdio_and_calls_tool(fake_yookassa):
    env = {
        "PYTHONPATH": str(SRC_DIR),
        "YOOKASSA_SHOP_ID": TEST_SHOP_ID,
        "YOOKASSA_SECRET_KEY": TEST_SECRET_KEY,
        "YOOKASSA_API_BASE": fake_yookassa.base_url,
    }

    async def session():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "agentsfera_mcp.yookassa"],
            env=env,
            cwd=str(SRC_DIR),
            keep_alive=False,
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            result = await client.call_tool(
                "yookassa_get_payment",
                {"payment_id": PAYMENT_SUCCEEDED_ID},
                raise_on_error=False,
            )
            text = result.content[0].text if result.content else ""
            return sorted(tool.name for tool in tools), bool(result.is_error), text

    names, is_error, text = asyncio.run(asyncio.wait_for(session(), timeout=60))
    assert names == EXPECTED_TOOLS
    assert is_error is False
    assert PAYMENT_SUCCEEDED_ID in text
    assert TEST_SECRET_KEY not in text
    assert TEST_SHOP_ID not in text
    request = fake_yookassa.requests[-1]
    assert request.path == f"{API_PREFIX}/payments/{PAYMENT_SUCCEEDED_ID}"
    assert request.headers["authorization"] == fake_yookassa.authorization
