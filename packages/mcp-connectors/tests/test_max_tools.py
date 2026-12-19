from __future__ import annotations

import json

import pytest

from fake_max import TEST_TOKEN, FakeMaxServer
from helpers import call_tool, list_tools
from agentsfera_mcp.max.client import MaxClient
from agentsfera_mcp.max.server import build_server

ALL_TOOLS = {
    "max_get_me",
    "max_send_message",
    "max_get_chat",
    "max_get_chat_members",
    "max_get_updates",
}


@pytest.fixture
def fake_max():
    with FakeMaxServer(TEST_TOKEN) as server:
        yield server


@pytest.fixture
def max_server(fake_max):
    client = MaxClient(token=TEST_TOKEN, api_base=fake_max.base_url)
    yield build_server(lambda: client)
    client.close()


def int_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "integer")


def test_tools_are_registered_with_annotations(max_server):
    tools = {tool.name: tool for tool in list_tools(max_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("max_")
        assert tool.description

    get_me = tools["max_get_me"].annotations
    assert get_me.readOnlyHint is True
    assert get_me.destructiveHint is False
    assert get_me.openWorldHint is True

    send = tools["max_send_message"].annotations
    assert send.readOnlyHint is False
    assert send.destructiveHint is False
    assert send.openWorldHint is True

    for name in ("max_get_chat", "max_get_chat_members"):
        assert tools[name].annotations.readOnlyHint is True
        assert tools[name].annotations.destructiveHint is False
        assert tools[name].annotations.openWorldHint is True

    updates = tools["max_get_updates"].annotations
    assert updates.readOnlyHint is True
    assert updates.destructiveHint is False
    assert updates.idempotentHint is False
    assert updates.openWorldHint is True


def test_send_message_schema_limits(max_server):
    tools = {tool.name: tool for tool in list_tools(max_server)}
    schema = tools["max_send_message"].inputSchema
    properties = schema["properties"]
    assert schema["required"] == ["text"]
    assert properties["text"]["minLength"] == 1
    assert properties["text"]["maxLength"] == 4000
    assert int_branch(properties["user_id"]) == {"minimum": 1, "type": "integer"}
    assert int_branch(properties["chat_id"]) == {"type": "integer"}
    assert properties["notify"]["default"] is True
    format_schema = properties["format"]
    assert format_schema["default"] is None
    assert next(branch["enum"] for branch in format_schema["anyOf"] if "enum" in branch) == ["markdown", "html"]
    assert properties["disable_link_preview"]["default"] is False
    for name in ("user_id", "chat_id", "format"):
        assert properties[name]["default"] is None


def test_get_chat_members_schema_limits(max_server):
    tools = {tool.name: tool for tool in list_tools(max_server)}
    schema = tools["max_get_chat_members"].inputSchema
    assert schema["required"] == ["chat_id"]
    properties = schema["properties"]
    assert properties["chat_id"]["type"] == "integer"
    assert int_branch(properties["marker"]) == {"type": "integer"}
    assert int_branch(properties["count"]) == {"minimum": 1, "maximum": 100, "type": "integer"}
    assert properties["count"]["default"] is None


def test_get_updates_schema_limits(max_server):
    tools = {tool.name: tool for tool in list_tools(max_server)}
    schema = tools["max_get_updates"].inputSchema
    assert "required" not in schema
    properties = schema["properties"]
    assert int_branch(properties["marker"]) == {"type": "integer"}
    assert int_branch(properties["limit"]) == {"minimum": 1, "maximum": 100, "type": "integer"}
    assert int_branch(properties["timeout"]) == {"minimum": 0, "maximum": 30, "type": "integer"}
    for name in ("marker", "limit", "timeout"):
        assert properties[name]["default"] is None


def test_get_me_returns_compact_bot_profile(max_server, fake_max):
    is_error, text = call_tool(max_server, "max_get_me")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "user_id": 7001,
        "first_name": "AgentSfera MAX Bot",
        "username": "agentsfera_test_bot",
        "is_bot": True,
        "last_activity_time": 1737500130100,
        "description": "Test bot for offline connector tests",
    }
    request = fake_max.requests[-1]
    assert request.path == "/me"
    assert request.headers["authorization"] == TEST_TOKEN


def test_send_message_returns_message_reference(max_server, fake_max):
    is_error, text = call_tool(max_server, "max_send_message", {"chat_id": 1001, "text": "Привет!"})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "mid": "mid.sent.1",
        "seq": 11,
        "recipient": {"chat_id": 1001, "chat_type": "chat"},
        "timestamp": 1700000200000,
    }
    request = fake_max.requests[-1]
    assert request.path == "/messages"
    assert request.query == {"chat_id": "1001"}
    assert request.body == {"text": "Привет!"}


def test_send_message_forwards_options(max_server, fake_max):
    is_error, text = call_tool(
        max_server,
        "max_send_message",
        {
            "user_id": 501,
            "text": "<b>Готово</b>",
            "notify": False,
            "format": "html",
            "disable_link_preview": True,
        },
    )
    assert is_error is False
    assert json.loads(text)["recipient"] == {"user_id": 501, "chat_type": "dialog"}
    request = fake_max.requests[-1]
    assert request.query == {"user_id": "501", "disable_link_preview": "true"}
    assert request.body == {"text": "<b>Готово</b>", "notify": False, "format": "html"}


def test_send_message_requires_exactly_one_target(max_server, fake_max):
    is_error, text = call_tool(max_server, "max_send_message", {"text": "hi"})
    assert is_error is True
    assert "user_id or chat_id" in text
    is_error, text = call_tool(max_server, "max_send_message", {"text": "hi", "user_id": 501, "chat_id": 1001})
    assert is_error is True
    assert "user_id or chat_id" in text
    assert fake_max.requests == []


@pytest.mark.parametrize(
    "arguments",
    [
        {"text": ""},
        {"text": "x" * 4001},
        {"chat_id": 1001, "text": "x", "format": "plain"},
        {"chat_id": 1001, "text": "x", "user_id": 0},
        {"chat_id": "not-an-int", "text": "x"},
        {"chat_id": 1001},
    ],
)
def test_send_message_rejects_invalid_arguments(max_server, fake_max, arguments):
    is_error, text = call_tool(max_server, "max_send_message", arguments)
    assert is_error is True
    assert text
    assert fake_max.requests == []


def test_get_chat_returns_chat_card(max_server, fake_max):
    is_error, text = call_tool(max_server, "max_get_chat", {"chat_id": 1001})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "chat_id": 1001,
        "type": "chat",
        "status": "active",
        "title": "Test Group",
        "participants_count": 2,
        "owner_id": 501,
        "is_public": False,
        "link": "https://max.ru/chat/1001",
        "description": "MAX test chat",
    }
    assert fake_max.requests[-1].path == "/chats/1001"


def test_get_chat_dialog_includes_dialog_user(max_server):
    is_error, text = call_tool(max_server, "max_get_chat", {"chat_id": 501})
    assert is_error is False
    data = json.loads(text)
    assert data["type"] == "dialog"
    assert "title" not in data
    assert data["dialog_with_user"] == {
        "user_id": 501,
        "first_name": "Ivan",
        "last_name": "Petrov",
        "is_bot": False,
    }


def test_get_chat_unknown_chat_surfaces_max_error(max_server):
    is_error, text = call_tool(max_server, "max_get_chat", {"chat_id": 999})
    assert is_error is True
    assert text.startswith("MAX API error 404: not.found: Resource not found")
    assert TEST_TOKEN not in text


def test_get_chat_members_returns_compact_members(max_server, fake_max):
    is_error, text = call_tool(max_server, "max_get_chat_members", {"chat_id": 1001})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 2,
        "members": [
            {
                "user_id": 501,
                "first_name": "Ivan",
                "last_name": "Petrov",
                "is_bot": False,
                "is_admin": True,
                "is_owner": True,
            },
            {
                "user_id": 502,
                "first_name": "Maria",
                "is_bot": False,
                "is_admin": False,
                "is_owner": False,
            },
        ],
    }
    request = fake_max.requests[-1]
    assert request.path == "/chats/1001/members"
    assert request.query == {}


def test_get_chat_members_forwards_paging(max_server, fake_max):
    is_error, text = call_tool(max_server, "max_get_chat_members", {"chat_id": 1001, "count": 1, "marker": 5})
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 1
    assert data["members"][0]["user_id"] == 501
    assert data["marker"] == 900
    assert fake_max.requests[-1].query == {"count": "1", "marker": "5"}


def test_get_chat_members_non_admin_error_is_actionable(max_server):
    is_error, text = call_tool(max_server, "max_get_chat_members", {"chat_id": 2002})
    assert is_error is True
    assert text.startswith("MAX API error 403: chat.denied: Bot is not an administrator of the chat")
    assert "the bot has no access to this chat or user" in text
    assert TEST_TOKEN not in text


@pytest.mark.parametrize("arguments", [{"count": 0}, {"count": 101}, {"count": "ten"}, {"chat_id": "group"}])
def test_get_chat_members_rejects_invalid_arguments(max_server, fake_max, arguments):
    is_error, _ = call_tool(max_server, "max_get_chat_members", arguments)
    assert is_error is True
    assert fake_max.requests == []


def test_get_updates_returns_compact_summaries(max_server, fake_max):
    is_error, text = call_tool(max_server, "max_get_updates")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 2,
        "updates": [
            {
                "type": "message_created",
                "timestamp": 1700000000000,
                "chat_id": 1001,
                "summary": "Ivan Petrov: Привет, бот",
            },
            {
                "type": "message_callback",
                "timestamp": 1700000100000,
                "chat_id": 501,
                "summary": "callback from Maria: approve:42",
            },
        ],
        "marker": 900,
    }
    request = fake_max.requests[-1]
    assert request.path == "/updates"
    assert request.query == {}


def test_get_updates_forwards_paging_arguments(max_server, fake_max):
    is_error, _ = call_tool(max_server, "max_get_updates", {"marker": 900, "limit": 50, "timeout": 25})
    assert is_error is False
    assert fake_max.requests[-1].query == {"marker": "900", "limit": "50", "timeout": "25"}


@pytest.mark.parametrize(
    "arguments",
    [{"marker": "abc"}, {"limit": 0}, {"limit": 101}, {"timeout": -1}, {"timeout": 31}],
)
def test_get_updates_rejects_out_of_range_arguments(max_server, fake_max, arguments):
    is_error, _ = call_tool(max_server, "max_get_updates", arguments)
    assert is_error is True
    assert fake_max.requests == []


def test_tool_surfaces_401_without_token(fake_max):
    fake_max.override(
        "/me",
        status=401,
        body=json.dumps({"code": "unauthorized", "message": "Invalid access token"}),
    )
    client = MaxClient(token=TEST_TOKEN, api_base=fake_max.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "max_get_me")
    finally:
        client.close()
    assert is_error is True
    assert text == "MAX API error 401: unauthorized: Invalid access token (check MAX_BOT_TOKEN)"
    assert TEST_TOKEN not in text


def test_missing_token_fails_clearly_on_tool_call(monkeypatch, fake_max):
    monkeypatch.delenv("MAX_BOT_TOKEN", raising=False)
    monkeypatch.delenv("MAX_API_BASE", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "max_get_me")
    assert is_error is True
    assert "Environment variable MAX_BOT_TOKEN is not set" in text
    assert fake_max.requests == []


def test_default_server_reads_env_and_api_base(fake_max, monkeypatch):
    monkeypatch.setenv("MAX_BOT_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("MAX_API_BASE", fake_max.base_url)
    server = build_server()
    is_error, text = call_tool(server, "max_get_me")
    assert is_error is False
    assert json.loads(text)["username"] == "agentsfera_test_bot"
    request = fake_max.requests[-1]
    assert request.path == "/me"
    assert request.headers["authorization"] == TEST_TOKEN
