from __future__ import annotations

import asyncio
import importlib
import sys

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from fake_bitrix24 import TEST_WEBHOOK_SECRET, FakeBitrix24Server
from helpers import SRC_DIR

EXPECTED_TOOLS = [
    "bitrix24_create_lead",
    "bitrix24_get_deal",
    "bitrix24_get_profile",
    "bitrix24_list_deals",
    "bitrix24_list_tasks",
]


@pytest.fixture
def fake_bitrix():
    with FakeBitrix24Server() as server:
        yield server


def test_main_runs_stdio_without_banner(monkeypatch):
    entry = importlib.import_module("agentsfera_mcp.bitrix24.__main__")
    calls = []
    monkeypatch.setattr(entry.mcp, "run", lambda **kwargs: calls.append(kwargs))
    entry.main()
    assert calls == [{"transport": "stdio", "show_banner": False}]


def test_python_module_starts_over_stdio_and_calls_tool(fake_bitrix):
    env = {
        "PYTHONPATH": str(SRC_DIR),
        "BITRIX24_WEBHOOK_URL": fake_bitrix.webhook_url,
    }

    async def session():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "agentsfera_mcp.bitrix24"],
            env=env,
            cwd=str(SRC_DIR),
            keep_alive=False,
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            result = await client.call_tool("bitrix24_get_profile", {}, raise_on_error=False)
            text = result.content[0].text if result.content else ""
            return sorted(tool.name for tool in tools), bool(result.is_error), text

    names, is_error, text = asyncio.run(asyncio.wait_for(session(), timeout=60))
    assert names == EXPECTED_TOOLS
    assert is_error is False
    assert "Klaus" in text
    assert TEST_WEBHOOK_SECRET not in text
    assert fake_bitrix.requests[-1].path == f"{fake_bitrix.prefix}profile.json"
