from __future__ import annotations

import pytest

from fake_telegram import TEST_TOKEN, FakeTelegramServer
from agentsfera_mcp.telegram.client import TelegramClient
from agentsfera_mcp.telegram.server import build_server


@pytest.fixture
def fake_telegram():
    with FakeTelegramServer(TEST_TOKEN) as server:
        yield server


@pytest.fixture
def telegram_server(fake_telegram):
    client = TelegramClient(token=TEST_TOKEN, api_base=fake_telegram.base_url)
    yield build_server(lambda: client)
    client.close()
