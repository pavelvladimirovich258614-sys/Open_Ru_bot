from __future__ import annotations

import asyncio
import importlib
import sys

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from fake_telegram import TEST_TOKEN
from helpers import SRC_DIR

EXPECTED_TOOLS = ["telegram_get_chat", "telegram_get_me", "telegram_get_updates", "telegram_send_message"]


def test_main_runs_stdio_without_banner(monkeypatch):
    entry = importlib.import_module("agentsfera_mcp.telegram.__main__")
    calls = []
    monkeypatch.setattr(entry.mcp, "run", lambda **kwargs: calls.append(kwargs))
    entry.main()
    assert calls == [{"transport": "stdio", "show_banner": False}]


def test_python_module_starts_over_stdio_and_calls_tool(fake_telegram):
    env = {
        "PYTHONPATH": str(SRC_DIR),
        "TELEGRAM_BOT_TOKEN": TEST_TOKEN,
        "TELEGRAM_API_BASE": fake_telegram.base_url,
    }

    async def session():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "agentsfera_mcp.telegram"],
            env=env,
            cwd=str(SRC_DIR),
            keep_alive=False,
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            result = await client.call_tool("telegram_get_me", {}, raise_on_error=False)
            text = result.content[0].text if result.content else ""
            return sorted(tool.name for tool in tools), bool(result.is_error), text

    names, is_error, text = asyncio.run(asyncio.wait_for(session(), timeout=60))
    assert names == EXPECTED_TOOLS
    assert is_error is False
    assert "agentsfera_test_bot" in text
    assert TEST_TOKEN not in text
