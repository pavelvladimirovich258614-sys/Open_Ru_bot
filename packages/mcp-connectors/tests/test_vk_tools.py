from __future__ import annotations

import json

import pytest

from fake_vk import TEST_TOKEN, FakeVkServer
from helpers import call_tool, list_tools
from agentsfera_mcp.vk.client import GROUP_FIELDS, USER_FIELDS, VkClient
from agentsfera_mcp.vk.server import build_server

ALL_TOOLS = {"vk_get_me", "vk_get_user", "vk_send_message", "vk_get_group"}


@pytest.fixture
def fake_vk():
    with FakeVkServer(TEST_TOKEN) as server:
        yield server


@pytest.fixture
def vk_server(fake_vk):
    client = VkClient(token=TEST_TOKEN, api_base=fake_vk.base_url)
    yield build_server(lambda: client)
    client.close()


def int_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "integer")


def test_tools_are_registered_with_annotations(vk_server):
    tools = {tool.name: tool for tool in list_tools(vk_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("vk_")
        assert tool.description

    for name in ("vk_get_me", "vk_get_user", "vk_get_group"):
        annotations = tools[name].annotations
        assert annotations.readOnlyHint is True
        assert annotations.destructiveHint is False
        assert annotations.openWorldHint is True

    send = tools["vk_send_message"].annotations
    assert send.readOnlyHint is False
    assert send.destructiveHint is False
    assert send.openWorldHint is True


def test_send_message_schema_limits(vk_server):
    tools = {tool.name: tool for tool in list_tools(vk_server)}
    schema = tools["vk_send_message"].inputSchema
    properties = schema["properties"]
    assert schema["required"] == ["message"]
    assert properties["message"]["minLength"] == 1
    assert properties["message"]["maxLength"] == 9000
    assert int_branch(properties["peer_id"]) == {"type": "integer"}
    assert int_branch(properties["user_id"]) == {"minimum": 1, "type": "integer"}
    assert int_branch(properties["random_id"]) == {"minimum": 1, "maximum": 2147483647, "type": "integer"}
    assert properties["random_id"]["default"] is None
    assert properties["dont_parse_links"]["default"] is False
    assert properties["disable_mentions"]["default"] is False
    for name in ("peer_id", "user_id"):
        assert properties[name]["default"] is None


def test_get_user_schema_limits(vk_server):
    tools = {tool.name: tool for tool in list_tools(vk_server)}
    properties = tools["vk_get_user"].inputSchema["properties"]
    assert tools["vk_get_user"].inputSchema["required"] == ["user_ids"]
    assert properties["user_ids"]["minLength"] == 1
    assert properties["user_ids"]["maxLength"] == 1000


def test_get_me_returns_user_card(vk_server, fake_vk):
    is_error, text = call_tool(vk_server, "vk_get_me")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "id": 1001,
        "first_name": "Ivan",
        "last_name": "Petrov",
        "screen_name": "ivan_test",
        "city": {"id": 1, "title": "Москва"},
        "is_closed": False,
        "verified": 1,
    }
    request = fake_vk.requests[-1]
    assert request.path == "/method/users.get"
    assert request.form == {"fields": USER_FIELDS, "v": "5.199"}
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"


def test_get_user_returns_compact_users(vk_server, fake_vk):
    is_error, text = call_tool(vk_server, "vk_get_user", {"user_ids": "1001,1002"})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "count": 2,
        "users": [
            {
                "id": 1001,
                "first_name": "Ivan",
                "last_name": "Petrov",
                "screen_name": "ivan_test",
                "city": {"id": 1, "title": "Москва"},
                "is_closed": False,
                "verified": 1,
            },
            {
                "id": 1002,
                "first_name": "Maria",
                "last_name": "Sidorova",
                "screen_name": "maria_test",
                "city": {"id": 2, "title": "Санкт-Петербург"},
                "is_closed": False,
            },
        ],
    }
    assert fake_vk.requests[-1].form == {"user_ids": "1001,1002", "fields": USER_FIELDS, "v": "5.199"}


def test_get_user_unknown_id_surfaces_vk_error(vk_server):
    is_error, text = call_tool(vk_server, "vk_get_user", {"user_ids": "999999"})
    assert is_error is True
    assert text == "VK API error 113: Invalid user id (invalid user id: check user_ids)"
    assert TEST_TOKEN not in text


def test_send_message_returns_message_id_and_target(vk_server, fake_vk):
    is_error, text = call_tool(vk_server, "vk_send_message", {"user_id": 1001, "message": "Привет!"})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {"message_id": 12345, "user_id": 1001}
    request = fake_vk.requests[-1]
    assert request.path == "/method/messages.send"
    form = dict(request.form)
    assert 1 <= int(form.pop("random_id")) <= 2**31 - 1
    assert form == {"user_id": "1001", "message": "Привет!", "v": "5.199"}


def test_send_message_peer_id_and_options(vk_server, fake_vk):
    is_error, text = call_tool(
        vk_server,
        "vk_send_message",
        {
            "peer_id": 2000000001,
            "message": "hi",
            "random_id": 777,
            "dont_parse_links": True,
            "disable_mentions": True,
        },
    )
    assert is_error is False
    assert json.loads(text) == {"message_id": 12345, "peer_id": 2000000001}
    assert fake_vk.requests[-1].form == {
        "peer_id": "2000000001",
        "message": "hi",
        "random_id": "777",
        "dont_parse_links": "1",
        "disable_mentions": "1",
        "v": "5.199",
    }


def test_send_message_requires_exactly_one_target(vk_server, fake_vk):
    is_error, text = call_tool(vk_server, "vk_send_message", {"message": "hi"})
    assert is_error is True
    assert "peer_id or user_id" in text
    is_error, text = call_tool(vk_server, "vk_send_message", {"message": "hi", "peer_id": 2000000001, "user_id": 1001})
    assert is_error is True
    assert "peer_id or user_id" in text
    assert fake_vk.requests == []


@pytest.mark.parametrize(
    "arguments",
    [
        {"message": ""},
        {"message": "x" * 9001},
        {"peer_id": 2000000001},
        {"message": "hi", "random_id": 0},
        {"message": "hi", "random_id": 2147483648},
        {"message": "hi", "user_id": 0},
        {"message": "hi", "peer_id": "chat"},
    ],
)
def test_send_message_rejects_invalid_arguments(vk_server, fake_vk, arguments):
    is_error, text = call_tool(vk_server, "vk_send_message", arguments)
    assert is_error is True
    assert text
    assert fake_vk.requests == []


def test_send_message_dialog_error_is_actionable(vk_server):
    is_error, text = call_tool(vk_server, "vk_send_message", {"user_id": 999999, "message": "hi"})
    assert is_error is True
    assert text == (
        "VK API error 901: Can't send messages for users without dialogs "
        "(the user has no dialog with the community, so the message was not sent)"
    )
    assert TEST_TOKEN not in text


def test_get_group_returns_compact_group(vk_server, fake_vk):
    is_error, text = call_tool(vk_server, "vk_get_group", {"group_id": "agentsfera_test"})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "id": 555,
        "name": "AgentSfera Test Community",
        "screen_name": "agentsfera_test",
        "type": "group",
        "members_count": 123,
        "description": "Test community for offline connector tests",
        "status": "Test status",
        "site": "https://example.invalid",
        "verified": 0,
        "is_closed": 0,
        "city": {"id": 1, "title": "Москва"},
    }
    assert fake_vk.requests[-1].form == {
        "group_id": "agentsfera_test",
        "fields": GROUP_FIELDS,
        "v": "5.199",
    }


def test_get_group_unknown_surfaces_vk_error(vk_server):
    is_error, text = call_tool(vk_server, "vk_get_group", {"group_id": "nope"})
    assert is_error is True
    assert text == (
        "VK API error 100: One of the parameters specified was missing or invalid: group_id is incorrect "
        "(check the method parameters)"
    )


def test_tool_surfaces_authorization_error_without_token(fake_vk):
    fake_vk.override(
        "users.get",
        status=200,
        body=json.dumps(
            {"error": {"error_code": 5, "error_msg": f"User authorization failed: invalid access_token ({TEST_TOKEN})."}}
        ),
    )
    client = VkClient(token=TEST_TOKEN, api_base=fake_vk.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "vk_get_me")
    finally:
        client.close()
    assert is_error is True
    assert TEST_TOKEN not in text
    assert text.startswith("VK API error 5: User authorization failed: invalid access_token (***).")
    assert "check VK_ACCESS_TOKEN" in text


def test_missing_token_fails_clearly_on_tool_call(monkeypatch, fake_vk):
    monkeypatch.delenv("VK_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("VK_API_BASE", raising=False)
    monkeypatch.delenv("VK_API_VERSION", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "vk_get_me")
    assert is_error is True
    assert "Environment variable VK_ACCESS_TOKEN is not set" in text
    assert fake_vk.requests == []


def test_default_server_reads_env_and_api_base(fake_vk, monkeypatch):
    monkeypatch.setenv("VK_ACCESS_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("VK_API_BASE", fake_vk.base_url)
    server = build_server()
    is_error, text = call_tool(server, "vk_get_me")
    assert is_error is False
    assert json.loads(text)["id"] == 1001
    request = fake_vk.requests[-1]
    assert request.path == "/method/users.get"
    assert request.form["v"] == "5.199"
    assert request.headers["authorization"] == f"Bearer {TEST_TOKEN}"
