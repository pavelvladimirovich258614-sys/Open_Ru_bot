from __future__ import annotations

import asyncio
import importlib
import sys

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from fake_max import TEST_TOKEN, FakeMaxServer
from helpers import SRC_DIR

EXPECTED_TOOLS = [
    "max_get_chat",
    "max_get_chat_members",
    "max_get_me",
    "max_get_updates",
    "max_send_message",
]


@pytest.fixture
def fake_max():
    with FakeMaxServer(TEST_TOKEN) as server:
        yield server


def test_main_runs_stdio_without_banner(monkeypatch):
    entry = importlib.import_module("agentsfera_mcp.max.__main__")
    calls = []
    monkeypatch.setattr(entry.mcp, "run", lambda **kwargs: calls.append(kwargs))
    entry.main()
    assert calls == [{"transport": "stdio", "show_banner": False}]


def test_python_module_starts_over_stdio_and_calls_tool(fake_max):
    env = {
        "PYTHONPATH": str(SRC_DIR),
        "MAX_BOT_TOKEN": TEST_TOKEN,
        "MAX_API_BASE": fake_max.base_url,
    }

    async def session():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "agentsfera_mcp.max"],
            env=env,
            cwd=str(SRC_DIR),
            keep_alive=False,
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            result = await client.call_tool("max_get_me", {}, raise_on_error=False)
            text = result.content[0].text if result.content else ""
            return sorted(tool.name for tool in tools), bool(result.is_error), text

    names, is_error, text = asyncio.run(asyncio.wait_for(session(), timeout=60))
    assert names == EXPECTED_TOOLS
    assert is_error is False
    assert "agentsfera_test_bot" in text
    assert TEST_TOKEN not in text
    assert fake_max.requests[-1].headers["authorization"] == TEST_TOKEN
