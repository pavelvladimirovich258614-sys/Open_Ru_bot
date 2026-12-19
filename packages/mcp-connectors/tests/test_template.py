from __future__ import annotations

import json

import pytest

from helpers import call_tool, list_tools
from agentsfera_mcp.runtime import ConfigError
from agentsfera_mcp.template.client import TOKEN_ENV, ExampleClient
from agentsfera_mcp.template.server import build_server


def test_template_server_registers_example_tools():
    server = build_server()
    tools = {tool.name: tool for tool in list_tools(server)}
    assert set(tools) == {"example_ping", "example_create_note"}
    assert tools["example_ping"].annotations.readOnlyHint is True
    assert tools["example_ping"].annotations.destructiveHint is False
    assert tools["example_create_note"].annotations.readOnlyHint is False
    assert tools["example_create_note"].annotations.destructiveHint is False
    assert tools["example_create_note"].annotations.openWorldHint is True
    schema = tools["example_create_note"].inputSchema
    assert schema["required"] == ["text"]
    assert schema["properties"]["text"]["maxLength"] == 2000


class StubClient:
    def ping(self):
        return {"status": "ok"}

    def create_note(self, text):
        return {"id": "note-1", "text": text}


def test_template_tools_use_injected_client():
    server = build_server(lambda: StubClient())
    is_error, text = call_tool(server, "example_ping")
    assert is_error is False
    assert json.loads(text) == {"status": "ok"}
    is_error, text = call_tool(server, "example_create_note", {"text": "Проверка"})
    assert is_error is False
    assert text == '{"id":"note-1","text":"Проверка"}'


def test_template_create_note_validates_text():
    server = build_server(lambda: StubClient())
    is_error, _ = call_tool(server, "example_create_note", {"text": ""})
    assert is_error is True


def test_template_from_env_requires_token(monkeypatch):
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        ExampleClient.from_env()
    assert "EXAMPLE_API_TOKEN" in str(excinfo.value)
