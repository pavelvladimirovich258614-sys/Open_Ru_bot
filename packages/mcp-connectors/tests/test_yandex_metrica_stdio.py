from __future__ import annotations

import asyncio
import importlib
import sys

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from fake_yandex_metrica import COUNTER_ID, TEST_TOKEN, FakeYandexMetricaServer
from helpers import SRC_DIR

EXPECTED_TOOLS = [
    "yandex_metrica_get_counter",
    "yandex_metrica_get_stats",
    "yandex_metrica_list_counters",
    "yandex_metrica_list_goals",
]


@pytest.fixture
def fake_metrica():
    with FakeYandexMetricaServer(TEST_TOKEN) as server:
        yield server


def test_main_runs_stdio_without_banner(monkeypatch):
    entry = importlib.import_module("agentsfera_mcp.yandex_metrica.__main__")
    calls = []
    monkeypatch.setattr(entry.mcp, "run", lambda **kwargs: calls.append(kwargs))
    entry.main()
    assert calls == [{"transport": "stdio", "show_banner": False}]


def test_python_module_starts_over_stdio_and_calls_tool(fake_metrica):
    env = {
        "PYTHONPATH": str(SRC_DIR),
        "YANDEX_METRICA_TOKEN": TEST_TOKEN,
        "YANDEX_METRICA_API_BASE": fake_metrica.base_url,
    }

    async def session():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "agentsfera_mcp.yandex_metrica"],
            env=env,
            cwd=str(SRC_DIR),
            keep_alive=False,
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            result = await client.call_tool(
                "yandex_metrica_get_counter",
                {"counter_id": COUNTER_ID},
                raise_on_error=False,
            )
            text = result.content[0].text if result.content else ""
            return sorted(tool.name for tool in tools), bool(result.is_error), text

    names, is_error, text = asyncio.run(asyncio.wait_for(session(), timeout=60))
    assert names == EXPECTED_TOOLS
    assert is_error is False
    assert "Сайт агентства" in text
    assert TEST_TOKEN not in text
    request = fake_metrica.requests[-1]
    assert request.path == f"/management/v1/counter/{COUNTER_ID}"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
