from __future__ import annotations

import asyncio
import importlib
import sys

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from fake_yandex_tracker import API_PREFIX, TEST_ORG_ID, TEST_TOKEN, FakeYandexTrackerServer
from helpers import SRC_DIR

EXPECTED_TOOLS = [
    "yandex_tracker_create_issue",
    "yandex_tracker_get_issue",
    "yandex_tracker_get_myself",
    "yandex_tracker_list_issues",
    "yandex_tracker_list_queues",
]


@pytest.fixture
def fake_tracker():
    with FakeYandexTrackerServer(TEST_TOKEN, TEST_ORG_ID) as server:
        yield server


def test_main_runs_stdio_without_banner(monkeypatch):
    entry = importlib.import_module("agentsfera_mcp.yandex_tracker.__main__")
    calls = []
    monkeypatch.setattr(entry.mcp, "run", lambda **kwargs: calls.append(kwargs))
    entry.main()
    assert calls == [{"transport": "stdio", "show_banner": False}]


def test_python_module_starts_over_stdio_and_calls_tool(fake_tracker):
    env = {
        "PYTHONPATH": str(SRC_DIR),
        "YANDEX_TRACKER_TOKEN": TEST_TOKEN,
        "YANDEX_TRACKER_ORG_ID": TEST_ORG_ID,
        "YANDEX_TRACKER_API_BASE": fake_tracker.base_url,
    }

    async def session():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "agentsfera_mcp.yandex_tracker"],
            env=env,
            cwd=str(SRC_DIR),
            keep_alive=False,
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            result = await client.call_tool("yandex_tracker_get_myself", {}, raise_on_error=False)
            text = result.content[0].text if result.content else ""
            return sorted(tool.name for tool in tools), bool(result.is_error), text

    names, is_error, text = asyncio.run(asyncio.wait_for(session(), timeout=60))
    assert names == EXPECTED_TOOLS
    assert is_error is False
    assert "username" in text
    assert TEST_TOKEN not in text
    request = fake_tracker.requests[-1]
    assert request.path == f"{API_PREFIX}/myself"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["x-org-id"] == TEST_ORG_ID
