from __future__ import annotations

import asyncio
import importlib
import sys

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from fake_yandex_disk import API_PREFIX, TEST_TOKEN, FakeYandexDiskServer
from helpers import SRC_DIR

EXPECTED_TOOLS = [
    "yandex_disk_get_disk_info",
    "yandex_disk_get_download_link",
    "yandex_disk_get_resource_meta",
    "yandex_disk_list",
]


@pytest.fixture
def fake_disk():
    with FakeYandexDiskServer(TEST_TOKEN) as server:
        yield server


def test_main_runs_stdio_without_banner(monkeypatch):
    entry = importlib.import_module("agentsfera_mcp.yandex_disk.__main__")
    calls = []
    monkeypatch.setattr(entry.mcp, "run", lambda **kwargs: calls.append(kwargs))
    entry.main()
    assert calls == [{"transport": "stdio", "show_banner": False}]


def test_python_module_starts_over_stdio_and_calls_tool(fake_disk):
    env = {
        "PYTHONPATH": str(SRC_DIR),
        "YANDEX_DISK_TOKEN": TEST_TOKEN,
        "YANDEX_DISK_API_BASE": fake_disk.base_url,
    }

    async def session():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "agentsfera_mcp.yandex_disk"],
            env=env,
            cwd=str(SRC_DIR),
            keep_alive=False,
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            result = await client.call_tool("yandex_disk_get_disk_info", {}, raise_on_error=False)
            text = result.content[0].text if result.content else ""
            return sorted(tool.name for tool in tools), bool(result.is_error), text

    names, is_error, text = asyncio.run(asyncio.wait_for(session(), timeout=60))
    assert names == EXPECTED_TOOLS
    assert is_error is False
    assert "test-user" in text
    assert TEST_TOKEN not in text
    request = fake_disk.requests[-1]
    assert request.path == f"{API_PREFIX}/"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
