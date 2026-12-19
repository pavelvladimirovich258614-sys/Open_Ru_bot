from __future__ import annotations

import asyncio
import importlib
import sys

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from fake_moysklad import API_PREFIX, TEST_TOKEN, FakeMoySkladServer
from helpers import SRC_DIR

EXPECTED_TOOLS = [
    "moysklad_get_stock",
    "moysklad_list_counterparties",
    "moysklad_list_products",
    "moysklad_whoami",
]


@pytest.fixture
def fake_moysklad():
    with FakeMoySkladServer(TEST_TOKEN) as server:
        yield server


def test_main_runs_stdio_without_banner(monkeypatch):
    entry = importlib.import_module("agentsfera_mcp.moysklad.__main__")
    calls = []
    monkeypatch.setattr(entry.mcp, "run", lambda **kwargs: calls.append(kwargs))
    entry.main()
    assert calls == [{"transport": "stdio", "show_banner": False}]


def test_python_module_starts_over_stdio_and_calls_tool(fake_moysklad):
    env = {
        "PYTHONPATH": str(SRC_DIR),
        "MOYSKLAD_TOKEN": TEST_TOKEN,
        "MOYSKLAD_API_BASE": fake_moysklad.base_url,
    }

    async def session():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "agentsfera_mcp.moysklad"],
            env=env,
            cwd=str(SRC_DIR),
            keep_alive=False,
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            result = await client.call_tool("moysklad_whoami", {}, raise_on_error=False)
            text = result.content[0].text if result.content else ""
            return sorted(tool.name for tool in tools), bool(result.is_error), text

    names, is_error, text = asyncio.run(asyncio.wait_for(session(), timeout=60))
    assert names == EXPECTED_TOOLS
    assert is_error is False
    assert "admin@test" in text
    assert TEST_TOKEN not in text
    request = fake_moysklad.requests[-1]
    assert request.path == f"{API_PREFIX}/context/employee"
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"
    assert request.headers["accept-encoding"] == "gzip"
