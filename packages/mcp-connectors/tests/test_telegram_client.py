from __future__ import annotations

import json
import socket

import pytest

from fake_telegram import TEST_TOKEN, FakeTelegramServer
from agentsfera_mcp.runtime import ConfigError, ConnectorError, USER_AGENT
from agentsfera_mcp.telegram.client import API_BASE_ENV, DEFAULT_API_BASE, TOKEN_ENV, TelegramClient


def make_client(server: FakeTelegramServer) -> TelegramClient:
    return TelegramClient(token=TEST_TOKEN, api_base=server.base_url)


def test_get_me_posts_to_bot_token_path(fake_telegram):
    client = make_client(fake_telegram)
    try:
        me = client.get_me()
    finally:
        client.close()
    assert me["id"] == 42
    assert me["username"] == "agentsfera_test_bot"
    assert len(fake_telegram.requests) == 1
    request = fake_telegram.requests[0]
    assert request.http_method == "POST"
    assert request.path == f"/bot{TEST_TOKEN}/getMe"
    assert request.body == {}
    assert request.headers["user-agent"] == USER_AGENT
    assert request.headers["content-type"] == "application/json"


def test_send_message_minimal_body(fake_telegram):
    client = make_client(fake_telegram)
    try:
        message = client.send_message(chat_id="501", text="Привет, Иван!")
    finally:
        client.close()
    assert message["message_id"] == 1001
    request = fake_telegram.requests[-1]
    assert request.path == f"/bot{TEST_TOKEN}/sendMessage"
    assert request.body == {"chat_id": "501", "text": "Привет, Иван!"}


def test_send_message_includes_only_requested_optional_fields(fake_telegram):
    client = make_client(fake_telegram)
    try:
        client.send_message(chat_id="501", text="plain")
        client.send_message(
            chat_id="@test_channel",
            text="<b>Готово</b>",
            parse_mode="HTML",
            disable_notification=True,
            disable_web_page_preview=True,
        )
    finally:
        client.close()
    assert fake_telegram.requests[0].body == {"chat_id": "501", "text": "plain"}
    assert fake_telegram.requests[1].body == {
        "chat_id": "@test_channel",
        "text": "<b>Готово</b>",
        "parse_mode": "HTML",
        "disable_notification": True,
        "disable_web_page_preview": True,
    }


def test_send_message_false_flags_are_omitted(fake_telegram):
    client = make_client(fake_telegram)
    try:
        client.send_message(chat_id="501", text="plain", disable_notification=False, disable_web_page_preview=False)
    finally:
        client.close()
    assert fake_telegram.requests[-1].body == {"chat_id": "501", "text": "plain"}


def test_get_chat(fake_telegram):
    client = make_client(fake_telegram)
    try:
        chat = client.get_chat("@test_channel")
    finally:
        client.close()
    assert chat == {"id": -1001234567890, "type": "channel", "title": "Test Channel", "username": "test_channel"}
    assert fake_telegram.requests[-1].path == f"/bot{TEST_TOKEN}/getChat"
    assert fake_telegram.requests[-1].body == {"chat_id": "@test_channel"}


def test_get_updates_sends_only_given_params(fake_telegram):
    client = make_client(fake_telegram)
    try:
        updates = client.get_updates()
        paged = client.get_updates(offset=700, limit=10, timeout=5)
    finally:
        client.close()
    assert [item["update_id"] for item in updates] == [700, 701]
    assert paged == updates
    assert fake_telegram.requests[0].body == {}
    assert fake_telegram.requests[1].body == {"offset": 700, "limit": 10, "timeout": 5}
    assert fake_telegram.requests[0].path == f"/bot{TEST_TOKEN}/getUpdates"


def test_unauthorized_error_is_actionable_and_never_contains_token(fake_telegram):
    fake_telegram.override(
        "getMe",
        status=401,
        body=json.dumps({"ok": False, "error_code": 401, "description": "Unauthorized"}),
    )
    client = make_client(fake_telegram)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == "Telegram API error 401: Unauthorized (check TELEGRAM_BOT_TOKEN)"
    assert TEST_TOKEN not in message


def test_error_description_echoing_token_is_redacted(fake_telegram):
    fake_telegram.override(
        "getMe",
        status=400,
        body=json.dumps({"ok": False, "error_code": 400, "description": f"Bad Request: token {TEST_TOKEN} is revoked"}),
    )
    client = make_client(fake_telegram)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert message.startswith("Telegram API error 400: Bad Request: token *** is revoked")


def test_rate_limit_error_mentions_retry_after(fake_telegram):
    fake_telegram.override(
        "sendMessage",
        status=429,
        body=json.dumps(
            {
                "ok": False,
                "error_code": 429,
                "description": "Too Many Requests: retry after 7",
                "parameters": {"retry_after": 7},
            }
        ),
    )
    client = make_client(fake_telegram)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.send_message(chat_id="501", text="hi")
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == "Telegram API error 429: Too Many Requests: retry after 7 (Telegram limits request rate; wait and retry later)"


def test_non_json_server_error_is_actionable_and_redacted(fake_telegram):
    fake_telegram.override("getMe", status=502, body="<html>Bad Gateway</html>")
    client = make_client(fake_telegram)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == "Telegram API error 502: unexpected non-JSON response (Bad Gateway)"
    assert TEST_TOKEN not in message


def test_unexpected_result_shape_is_reported(fake_telegram):
    fake_telegram.override("getMe", status=200, body=json.dumps({"ok": True, "result": "not-a-dict"}))
    client = make_client(fake_telegram)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    assert str(excinfo.value) == "Telegram API returned an unexpected getMe result"


def test_network_error_on_refused_connection():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    client = TelegramClient(token=TEST_TOKEN, api_base=f"http://127.0.0.1:{port}")
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_me()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert f"Could not connect to Telegram API at http://127.0.0.1:{port} while calling getMe" in message


def test_from_env_requires_token(monkeypatch):
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        TelegramClient.from_env()
    message = str(excinfo.value)
    assert "TELEGRAM_BOT_TOKEN" in message
    assert "not set" in message
    assert "@BotFather" in message


def test_from_env_uses_token_and_api_base_override(fake_telegram, monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    monkeypatch.setenv(API_BASE_ENV, fake_telegram.base_url)
    client = TelegramClient.from_env()
    try:
        me = client.get_me()
    finally:
        client.close()
    assert me["id"] == 42
    assert fake_telegram.requests[-1].path == f"/bot{TEST_TOKEN}/getMe"


def test_default_api_base_is_public_telegram():
    assert DEFAULT_API_BASE == "https://api.telegram.org"


def test_blank_token_is_rejected():
    with pytest.raises(ConfigError) as excinfo:
        TelegramClient(token="   ")
    assert "TELEGRAM_BOT_TOKEN" in str(excinfo.value)
