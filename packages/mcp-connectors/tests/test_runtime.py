from __future__ import annotations

import json

import httpx
import pytest
from fastmcp.exceptions import ToolError

from agentsfera_mcp.runtime import (
    USER_AGENT,
    ConfigError,
    ConnectorError,
    api_error,
    create_http_client,
    create_server,
    json_result,
    network_error,
    optional_env,
    redact,
    require_env,
)

SECRET = "123456:SECRET-token_value"


def test_redact_replaces_every_occurrence():
    text = f"POST https://api.telegram.org/bot{SECRET}/getMe failed for {SECRET}"
    redacted = redact(text, [SECRET])
    assert SECRET not in redacted
    assert redacted == "POST https://api.telegram.org/bot***/getMe failed for ***"
    assert redacted.count("***") == 2


def test_redact_prefers_longer_secrets():
    assert redact("value=abcdef", ["abc", "abcdef"]) == "value=***"
    assert redact("abc and abcdef", ["abc", "abcdef"]) == "*** and ***"


def test_redact_ignores_empty_secrets_and_keeps_plain_text():
    assert redact("hello world", ["", None]) == "hello world"
    assert redact("", [SECRET]) == ""


def test_require_env_missing_names_variable_and_hint(monkeypatch):
    monkeypatch.delenv("AGENTSFERA_TEST_TOKEN", raising=False)
    with pytest.raises(ConfigError) as excinfo:
        require_env("AGENTSFERA_TEST_TOKEN", hint="Set it in the connector settings.")
    message = str(excinfo.value)
    assert message == "Environment variable AGENTSFERA_TEST_TOKEN is not set. Set it in the connector settings."
    assert isinstance(excinfo.value, ConnectorError)
    assert isinstance(excinfo.value, ToolError)


def test_require_env_blank_value_is_missing(monkeypatch):
    monkeypatch.setenv("AGENTSFERA_TEST_TOKEN", "   ")
    with pytest.raises(ConfigError) as excinfo:
        require_env("AGENTSFERA_TEST_TOKEN")
    assert str(excinfo.value) == "Environment variable AGENTSFERA_TEST_TOKEN is not set"


def test_require_env_returns_stripped_value(monkeypatch):
    monkeypatch.setenv("AGENTSFERA_TEST_TOKEN", f"  {SECRET}  ")
    assert require_env("AGENTSFERA_TEST_TOKEN") == SECRET


def test_optional_env_falls_back_on_missing_and_blank(monkeypatch):
    monkeypatch.delenv("AGENTSFERA_TEST_BASE", raising=False)
    assert optional_env("AGENTSFERA_TEST_BASE", "https://default.invalid") == "https://default.invalid"
    monkeypatch.setenv("AGENTSFERA_TEST_BASE", "  ")
    assert optional_env("AGENTSFERA_TEST_BASE", "https://default.invalid") == "https://default.invalid"
    monkeypatch.setenv("AGENTSFERA_TEST_BASE", " http://127.0.0.1:8080 ")
    assert optional_env("AGENTSFERA_TEST_BASE", "https://default.invalid") == "http://127.0.0.1:8080"


def test_create_http_client_defaults():
    client = create_http_client()
    try:
        assert client.headers["user-agent"] == USER_AGENT == "AgentSfera-MCP/1.0"
        assert client.headers["accept"] == "application/json"
        assert client.timeout.connect == 5.0
        assert client.timeout.read == 30.0
        assert client.follow_redirects is False
    finally:
        client.close()


def test_create_http_client_accepts_custom_timeout_and_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    client = create_http_client(timeout=httpx.Timeout(7.5), transport=httpx.MockTransport(handler))
    try:
        assert client.timeout.connect == 7.5
        assert client.timeout.read == 7.5
        response = client.get("http://example.invalid/ping")
        assert response.json() == {"ok": True}
    finally:
        client.close()


def test_create_server_sets_name_and_instructions():
    server = create_server("agentsfera-demo", "Demo instructions")
    assert server.name == "agentsfera-demo"
    assert server.instructions == "Demo instructions"


def test_json_result_is_compact_and_keeps_cyrillic():
    text = json_result({"title": "Привет", "id": 1})
    assert text == '{"title":"Привет","id":1}'
    assert json.loads(text) == {"title": "Привет", "id": 1}


def test_api_error_redacts_secret_and_appends_hint():
    error = api_error(
        "Telegram",
        400,
        f"Bad Request: token {SECRET} is revoked",
        secrets=[SECRET],
        hint="check the arguments",
    )
    assert isinstance(error, ConnectorError)
    assert str(error) == "Telegram API error 400: Bad Request: token *** is revoked (check the arguments)"


def test_network_error_connect_is_actionable_and_redacted():
    request = httpx.Request("POST", f"http://127.0.0.1:1/bot{SECRET}/getMe")
    error = network_error(
        "Telegram",
        "getMe",
        httpx.ConnectError("connection refused", request=request),
        secrets=[SECRET],
        target="http://127.0.0.1:1",
    )
    message = str(error)
    assert SECRET not in message
    assert "Could not connect to Telegram API at http://127.0.0.1:1 while calling getMe" in message
    assert "API base URL" in message


def test_network_error_timeout_is_actionable():
    request = httpx.Request("POST", f"http://127.0.0.1:1/bot{SECRET}/getMe")
    error = network_error("Telegram", "getMe", httpx.ReadTimeout("timed out", request=request), secrets=[SECRET])
    message = str(error)
    assert SECRET not in message
    assert message.startswith("Telegram API request timed out while calling getMe")


def test_network_error_other_transport_failure_redacts_message():
    request = httpx.Request("POST", f"http://127.0.0.1:1/bot{SECRET}/getMe")
    error = network_error(
        "Telegram",
        "getMe",
        httpx.RemoteProtocolError(f"peer closed connection for /bot{SECRET}/getMe", request=request),
        secrets=[SECRET],
    )
    message = str(error)
    assert SECRET not in message
    assert message == "Telegram API request failed while calling getMe: RemoteProtocolError: peer closed connection for /bot***/getMe"
