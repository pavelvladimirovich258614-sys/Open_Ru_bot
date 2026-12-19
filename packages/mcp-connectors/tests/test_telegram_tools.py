from __future__ import annotations

import json

import pytest

from fake_telegram import TEST_TOKEN
from helpers import call_tool, list_tools
from agentsfera_mcp.telegram.client import TelegramClient
from agentsfera_mcp.telegram.server import build_server

ALL_TOOLS = {"telegram_get_me", "telegram_send_message", "telegram_get_chat", "telegram_get_updates"}


def int_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "integer")


def test_tools_are_registered_with_annotations(telegram_server):
    tools = {tool.name: tool for tool in list_tools(telegram_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("telegram_")
        assert tool.description

    get_me = tools["telegram_get_me"].annotations
    assert get_me.readOnlyHint is True
    assert get_me.destructiveHint is False
    assert get_me.openWorldHint is True

    send = tools["telegram_send_message"].annotations
    assert send.readOnlyHint is False
    assert send.destructiveHint is False
    assert send.openWorldHint is True

    assert tools["telegram_get_chat"].annotations.readOnlyHint is True
    assert tools["telegram_get_chat"].annotations.destructiveHint is False
    assert tools["telegram_get_updates"].annotations.readOnlyHint is True
    assert tools["telegram_get_updates"].annotations.openWorldHint is True


def test_send_message_schema_limits(telegram_server):
    tools = {tool.name: tool for tool in list_tools(telegram_server)}
    schema = tools["telegram_send_message"].inputSchema
    properties = schema["properties"]
    assert set(schema["required"]) == {"chat_id", "text"}
    assert properties["text"]["minLength"] == 1
    assert properties["text"]["maxLength"] == 4096
    parse_mode = properties["parse_mode"]
    assert parse_mode["default"] is None
    assert next(branch["enum"] for branch in parse_mode["anyOf"] if "enum" in branch) == ["HTML", "MarkdownV2"]
    assert properties["disable_notification"]["default"] is False
    assert properties["disable_web_page_preview"]["default"] is False


def test_get_updates_schema_limits(telegram_server):
    tools = {tool.name: tool for tool in list_tools(telegram_server)}
    schema = tools["telegram_get_updates"].inputSchema
    assert "required" not in schema
    properties = schema["properties"]
    assert int_branch(properties["offset"])["type"] == "integer"
    assert "minimum" not in int_branch(properties["offset"])
    assert int_branch(properties["limit"]) == {"minimum": 1, "maximum": 100, "type": "integer"}
    assert int_branch(properties["timeout"]) == {"minimum": 0, "maximum": 30, "type": "integer"}
    for name in ("offset", "limit", "timeout"):
        assert properties[name]["default"] is None


def test_get_me_returns_compact_bot_profile(telegram_server, fake_telegram):
    is_error, text = call_tool(telegram_server, "telegram_get_me")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "id": 42,
        "is_bot": True,
        "first_name": "AgentSfera Test",
        "username": "agentsfera_test_bot",
        "can_join_groups": True,
        "can_read_all_group_messages": False,
    }
    assert fake_telegram.requests[-1].path == f"/bot{TEST_TOKEN}/getMe"


def test_send_message_returns_message_reference(telegram_server, fake_telegram):
    is_error, text = call_tool(telegram_server, "telegram_send_message", {"chat_id": "501", "text": "Привет, Иван!"})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "message_id": 1001,
        "chat": {"id": 501, "type": "private", "username": "ivan_test"},
        "date": 1700000100,
    }
    request = fake_telegram.requests[-1]
    assert request.path == f"/bot{TEST_TOKEN}/sendMessage"
    assert request.body == {"chat_id": "501", "text": "Привет, Иван!"}


def test_send_message_forwards_formatting_and_flags(telegram_server, fake_telegram):
    is_error, text = call_tool(
        telegram_server,
        "telegram_send_message",
        {
            "chat_id": "@test_channel",
            "text": "<b>Готово</b>",
            "parse_mode": "HTML",
            "disable_notification": True,
            "disable_web_page_preview": True,
        },
    )
    assert is_error is False
    assert json.loads(text)["chat"] == {
        "id": -1001234567890,
        "type": "channel",
        "title": "Test Channel",
        "username": "test_channel",
    }
    assert fake_telegram.requests[-1].body == {
        "chat_id": "@test_channel",
        "text": "<b>Готово</b>",
        "parse_mode": "HTML",
        "disable_notification": True,
        "disable_web_page_preview": True,
    }


@pytest.mark.parametrize(
    "arguments",
    [
        {"chat_id": "501", "text": ""},
        {"chat_id": "501", "text": "x" * 4097},
        {"chat_id": "", "text": "Привет"},
        {"chat_id": "501", "text": "Привет", "parse_mode": "Markdown"},
        {"chat_id": "501", "text": "Привет", "parse_mode": "MarkdownV1"},
        {"chat_id": "501"},
        {"text": "Привет"},
    ],
)
def test_send_message_rejects_invalid_arguments(telegram_server, fake_telegram, arguments):
    is_error, text = call_tool(telegram_server, "telegram_send_message", arguments)
    assert is_error is True
    assert text
    assert fake_telegram.requests == []


def test_get_chat_returns_channel_card(telegram_server, fake_telegram):
    is_error, text = call_tool(telegram_server, "telegram_get_chat", {"chat_id": "@test_channel"})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "id": -1001234567890,
        "type": "channel",
        "title": "Test Channel",
        "username": "test_channel",
    }
    request = fake_telegram.requests[-1]
    assert request.path == f"/bot{TEST_TOKEN}/getChat"
    assert request.body == {"chat_id": "@test_channel"}


def test_get_chat_unknown_chat_surfaces_telegram_error(telegram_server):
    is_error, text = call_tool(telegram_server, "telegram_get_chat", {"chat_id": "not-a-chat"})
    assert is_error is True
    assert text.startswith("Telegram API error 400: Bad Request: chat not found")
    assert TEST_TOKEN not in text


def test_get_updates_returns_compact_summaries(telegram_server, fake_telegram):
    is_error, text = call_tool(telegram_server, "telegram_get_updates")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 2,
        "updates": [
            {"update_id": 700, "kind": "message", "summary": "@ivan_test in @ivan_test: Privet, bot"},
            {"update_id": 701, "kind": "callback_query", "summary": "callback from Maria: approve:42"},
        ],
        "next_offset": 702,
    }
    request = fake_telegram.requests[-1]
    assert request.path == f"/bot{TEST_TOKEN}/getUpdates"
    assert request.body == {}


def test_get_updates_forwards_paging_arguments(telegram_server, fake_telegram):
    is_error, _ = call_tool(telegram_server, "telegram_get_updates", {"offset": 700, "limit": 50, "timeout": 25})
    assert is_error is False
    assert fake_telegram.requests[-1].body == {"offset": 700, "limit": 50, "timeout": 25}


@pytest.mark.parametrize("arguments", [{"limit": 0}, {"limit": 101}, {"timeout": -1}, {"timeout": 31}, {"limit": "ten"}])
def test_get_updates_rejects_out_of_range_arguments(telegram_server, fake_telegram, arguments):
    is_error, _ = call_tool(telegram_server, "telegram_get_updates", arguments)
    assert is_error is True
    assert fake_telegram.requests == []


def test_tool_surfaces_401_without_token(fake_telegram):
    fake_telegram.override(
        "getMe",
        status=401,
        body=json.dumps({"ok": False, "error_code": 401, "description": "Unauthorized"}),
    )
    client = TelegramClient(token=TEST_TOKEN, api_base=fake_telegram.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "telegram_get_me")
    finally:
        client.close()
    assert is_error is True
    assert text == "Telegram API error 401: Unauthorized (check TELEGRAM_BOT_TOKEN)"
    assert TEST_TOKEN not in text


def test_missing_token_fails_clearly_on_tool_call(monkeypatch, fake_telegram):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_API_BASE", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "telegram_get_me")
    assert is_error is True
    assert "Environment variable TELEGRAM_BOT_TOKEN is not set" in text
    assert fake_telegram.requests == []


def test_default_server_reads_env_and_api_base(fake_telegram, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("TELEGRAM_API_BASE", fake_telegram.base_url)
    server = build_server()
    is_error, text = call_tool(server, "telegram_get_me")
    assert is_error is False
    assert json.loads(text)["username"] == "agentsfera_test_bot"
    assert fake_telegram.requests[-1].path == f"/bot{TEST_TOKEN}/getMe"
