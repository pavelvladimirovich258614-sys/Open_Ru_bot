from __future__ import annotations

import json
import socket

import pytest

from fake_max import TEST_TOKEN, FakeMaxServer
from agentsfera_mcp.max.client import API_BASE_ENV, DEFAULT_API_BASE, TOKEN_ENV, MaxClient
from agentsfera_mcp.runtime import ConfigError, ConnectorError, USER_AGENT


@pytest.fixture
def fake_max():
    with FakeMaxServer(TEST_TOKEN) as server:
        yield server


def make_client(server: FakeMaxServer) -> MaxClient:
    return MaxClient(token=TEST_TOKEN, api_base=server.base_url)


def test_get_me_sends_get_with_authorization_header(fake_max):
    client = make_client(fake_max)
    try:
        me = client.get_me()
    finally:
        client.close()
    assert me["user_id"] == 7001
    assert me["username"] == "agentsfera_test_bot"
    assert len(fake_max.requests) == 1
    request = fake_max.requests[0]
    assert request.http_method == "GET"
    assert request.path == "/me"
    assert request.query == {}
    assert request.body is None
    assert request.headers["authorization"] == TEST_TOKEN
    assert request.headers["user-agent"] == USER_AGENT
    assert TEST_TOKEN not in request.path
    assert TEST_TOKEN not in json.dumps(request.query)


def test_send_message_minimal_request(fake_max):
    client = make_client(fake_max)
    try:
        message = client.send_message(chat_id=1001, text="Привет, Иван!")
    finally:
        client.close()
    assert message["body"]["mid"] == "mid.sent.1"
    request = fake_max.requests[-1]
    assert request.http_method == "POST"
    assert request.path == "/messages"
    assert request.query == {"chat_id": "1001"}
    assert request.body == {"text": "Привет, Иван!"}
    assert request.headers["content-type"].startswith("application/json")


def test_send_message_forwards_options(fake_max):
    client = make_client(fake_max)
    try:
        client.send_message(chat_id=1001, text="plain")
        client.send_message(
            user_id=501,
            text="<b>Готово</b>",
            notify=False,
            format="html",
            disable_link_preview=True,
        )
    finally:
        client.close()
    assert fake_max.requests[0].query == {"chat_id": "1001"}
    assert fake_max.requests[0].body == {"text": "plain"}
    assert fake_max.requests[1].query == {"user_id": "501", "disable_link_preview": "true"}
    assert fake_max.requests[1].body == {"text": "<b>Готово</b>", "notify": False, "format": "html"}


def test_send_message_requires_exactly_one_target(fake_max):
    client = make_client(fake_max)
    try:
        with pytest.raises(ConnectorError) as neither:
            client.send_message(text="hi")
        with pytest.raises(ConnectorError) as both:
            client.send_message(user_id=501, chat_id=1001, text="hi")
    finally:
        client.close()
    assert "exactly one of user_id or chat_id" in str(neither.value)
    assert "exactly one of user_id or chat_id" in str(both.value)
    assert fake_max.requests == []


def test_get_chat(fake_max):
    client = make_client(fake_max)
    try:
        chat = client.get_chat(1001)
    finally:
        client.close()
    assert chat["chat_id"] == 1001
    assert chat["title"] == "Test Group"
    request = fake_max.requests[-1]
    assert request.http_method == "GET"
    assert request.path == "/chats/1001"
    assert request.query == {}


def test_get_chat_members_forwards_paging(fake_max):
    client = make_client(fake_max)
    try:
        first = client.get_chat_members(1001)
        paged = client.get_chat_members(1001, marker=900, count=1)
    finally:
        client.close()
    assert len(first["members"]) == 2
    assert "marker" not in first or first["marker"] is None
    assert len(paged["members"]) == 1
    assert paged["marker"] == 900
    assert fake_max.requests[0].path == "/chats/1001/members"
    assert fake_max.requests[0].query == {}
    assert fake_max.requests[1].query == {"marker": "900", "count": "1"}


def test_get_updates_forwards_paging(fake_max):
    client = make_client(fake_max)
    try:
        updates = client.get_updates()
        paged = client.get_updates(marker=900, limit=1, timeout=5)
    finally:
        client.close()
    assert [item["update_type"] for item in updates["updates"]] == ["message_created", "message_callback"]
    assert updates["marker"] == 900
    assert len(paged["updates"]) == 1
    assert fake_max.requests[0].path == "/updates"
    assert fake_max.requests[0].query == {}
    assert fake_max.requests[1].query == {"marker": "900", "limit": "1", "timeout": "5"}


def test_unauthorized_error_is_actionable_and_never_contains_token(fake_max):
    fake_max.override(
        "/me",
        status=401,
        body=json.dumps({"code": "unauthorized", "message": "Invalid access token"}),
    )
    client = make_client(fake_max)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == "MAX API error 401: unauthorized: Invalid access token (check MAX_BOT_TOKEN)"
    assert TEST_TOKEN not in message


def test_error_message_echoing_token_is_redacted(fake_max):
    fake_max.override(
        "/me",
        status=400,
        body=json.dumps({"code": "proto.payload", "message": f"token {TEST_TOKEN} is revoked"}),
    )
    client = make_client(fake_max)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert message.startswith("MAX API error 400: proto.payload: token *** is revoked")


def test_forbidden_send_error_has_hint_and_redacts_token(fake_max):
    fake_max.override(
        "/messages",
        status=403,
        body=json.dumps({"code": "chat.denied", "message": f"Bot has no access ({TEST_TOKEN})"}),
    )
    client = make_client(fake_max)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.send_message(chat_id=1001, text="hi")
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert message.startswith("MAX API error 403: chat.denied: Bot has no access (***)")
    assert "(the bot has no access to this chat or user" in message


def test_error_without_code_or_message_falls_back_to_reason(fake_max):
    fake_max.override("/me", status=429, body=json.dumps({"success": False}))
    client = make_client(fake_max)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "MAX API error 429: unexpected response without error details (Too Many Requests) "
        "(MAX limits request rate; wait and retry later)"
    )


def test_http_200_with_success_false_is_reported(fake_max):
    fake_max.override(
        "/me",
        status=200,
        body=json.dumps({"success": False, "code": "not.found", "message": "Resource not found"}),
    )
    client = make_client(fake_max)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == "MAX API error 200: not.found: Resource not found"


def test_non_json_server_error_is_actionable_and_redacted(fake_max):
    fake_max.override("/me", status=502, body="<html>Bad Gateway</html>")
    client = make_client(fake_max)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == "MAX API error 502: unexpected non-JSON response (Bad Gateway)"
    assert TEST_TOKEN not in message


def test_unexpected_result_shape_is_reported(fake_max):
    fake_max.override("/me", status=200, body=json.dumps(["not", "a", "dict"]))
    client = make_client(fake_max)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    assert str(excinfo.value) == "MAX API returned an unexpected GET /me result"


def test_send_message_without_message_envelope_is_reported(fake_max):
    fake_max.override("/messages", status=200, body=json.dumps({"success": True}))
    client = make_client(fake_max)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.send_message(chat_id=1001, text="hi")
    finally:
        client.close()
    assert str(excinfo.value) == "MAX API returned an unexpected POST /messages result"


def test_network_error_on_refused_connection():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    client = MaxClient(token=TEST_TOKEN, api_base=f"http://127.0.0.1:{port}")
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert f"Could not connect to MAX API at http://127.0.0.1:{port} while calling GET /me" in message


def test_from_env_requires_token(monkeypatch):
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        MaxClient.from_env()
    message = str(excinfo.value)
    assert "MAX_BOT_TOKEN" in message
    assert "not set" in message
    assert "business.max.ru" in message


def test_from_env_uses_token_and_api_base_override(fake_max, monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    monkeypatch.setenv(API_BASE_ENV, fake_max.base_url)
    client = MaxClient.from_env()
    try:
        me = client.get_me()
    finally:
        client.close()
    assert me["user_id"] == 7001
    assert fake_max.requests[-1].headers["authorization"] == TEST_TOKEN


def test_default_api_base_is_official_platform_api():
    assert DEFAULT_API_BASE == "https://platform-api2.max.ru"


def test_blank_token_is_rejected():
    with pytest.raises(ConfigError) as excinfo:
        MaxClient(token="   ")
    assert "MAX_BOT_TOKEN" in str(excinfo.value)
