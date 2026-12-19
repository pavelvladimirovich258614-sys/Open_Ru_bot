from __future__ import annotations

import asyncio
import importlib
import sys

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from fake_yclients import (
    API_PREFIX,
    COMPANY_ID,
    TEST_PARTNER_TOKEN,
    TEST_USER_TOKEN,
    FakeYClientsServer,
)
from helpers import SRC_DIR

EXPECTED_TOOLS = [
    "yclients_get_company",
    "yclients_list_companies",
    "yclients_list_records",
    "yclients_list_services",
    "yclients_list_staff",
]


@pytest.fixture
def fake_yclients():
    with FakeYClientsServer(TEST_PARTNER_TOKEN, TEST_USER_TOKEN) as server:
        yield server


def test_main_runs_stdio_without_banner(monkeypatch):
    entry = importlib.import_module("agentsfera_mcp.yclients.__main__")
    calls = []
    monkeypatch.setattr(entry.mcp, "run", lambda **kwargs: calls.append(kwargs))
    entry.main()
    assert calls == [{"transport": "stdio", "show_banner": False}]


def test_python_module_starts_over_stdio_and_calls_tool(fake_yclients):
    env = {
        "PYTHONPATH": str(SRC_DIR),
        "YCLIENTS_PARTNER_TOKEN": TEST_PARTNER_TOKEN,
        "YCLIENTS_USER_TOKEN": TEST_USER_TOKEN,
        "YCLIENTS_API_BASE": fake_yclients.base_url,
    }

    async def session():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "agentsfera_mcp.yclients"],
            env=env,
            cwd=str(SRC_DIR),
            keep_alive=False,
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            result = await client.call_tool(
                "yclients_list_companies",
                {},
                raise_on_error=False,
            )
            text = result.content[0].text if result.content else ""
            return sorted(tool.name for tool in tools), bool(result.is_error), text

    names, is_error, text = asyncio.run(asyncio.wait_for(session(), timeout=60))
    assert names == EXPECTED_TOOLS
    assert is_error is False
    assert "Салон Аврора" in text
    assert TEST_PARTNER_TOKEN not in text
    assert TEST_USER_TOKEN not in text
    request = fake_yclients.requests[-1]
    assert request.path == f"{API_PREFIX}/companies"
    assert request.headers["authorization"] == fake_yclients.authorization
