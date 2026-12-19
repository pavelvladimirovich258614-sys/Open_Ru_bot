from __future__ import annotations

import json

import pytest

from fake_yandex_disk import API_PREFIX, CREATED, DISK_INFO, DOWNLOAD_HREF, MODIFIED, TEST_TOKEN, FakeYandexDiskServer
from helpers import call_tool, list_tools
from agentsfera_mcp.runtime import USER_AGENT
from agentsfera_mcp.yandex_disk.client import YandexDiskClient
from agentsfera_mcp.yandex_disk.server import build_server

ALL_TOOLS = {
    "yandex_disk_get_disk_info",
    "yandex_disk_get_download_link",
    "yandex_disk_get_resource_meta",
    "yandex_disk_list",
}

COMPACT_PHOTO = {
    "path": "disk:/фото.png",
    "name": "фото.png",
    "type": "file",
    "size": 34567,
    "created": CREATED,
    "modified": MODIFIED,
    "mime_type": "image/png",
    "media_type": "image",
    "md5": "4334dc6379c8f95ddf11b9508cfea271",
}

COMPACT_DOCUMENTS_DIR = {
    "path": "disk:/Документы",
    "name": "Документы",
    "type": "dir",
    "created": CREATED,
    "modified": MODIFIED,
}


@pytest.fixture
def fake_disk():
    with FakeYandexDiskServer(TEST_TOKEN) as server:
        yield server


@pytest.fixture
def disk_server(fake_disk):
    client = YandexDiskClient(token=TEST_TOKEN, api_base=fake_disk.base_url)
    yield build_server(lambda: client)
    client.close()


def int_branch(prop: dict) -> dict:
    return next(branch for branch in prop["anyOf"] if branch.get("type") == "integer")


def test_tools_are_registered_with_annotations(disk_server):
    tools = {tool.name: tool for tool in list_tools(disk_server)}
    assert set(tools) == ALL_TOOLS
    for tool in tools.values():
        assert tool.name.startswith("yandex_disk_")
        assert tool.description
        annotations = tool.annotations
        assert annotations.readOnlyHint is True
        assert annotations.destructiveHint is False
        assert annotations.openWorldHint is True


def test_list_tool_schema_limits(disk_server):
    tools = {tool.name: tool for tool in list_tools(disk_server)}
    schema = tools["yandex_disk_list"].inputSchema
    assert schema.get("required", []) == []
    props = schema["properties"]
    assert props["path"]["type"] == "string"
    assert props["path"]["default"] == "disk:/"
    assert props["path"]["minLength"] == 1
    assert props["path"]["maxLength"] == 1024
    assert props["limit"]["type"] == "integer"
    assert props["limit"]["minimum"] == 1
    assert props["limit"]["maximum"] == 100
    assert props["limit"]["default"] == 20
    assert int_branch(props["offset"]) == {"minimum": 0, "type": "integer"}
    assert props["offset"]["default"] is None
    for name in ("yandex_disk_get_resource_meta", "yandex_disk_get_download_link"):
        tool_schema = tools[name].inputSchema
        assert tool_schema["required"] == ["path"]
        assert tool_schema["properties"]["path"]["maxLength"] == 1024


def test_get_disk_info_returns_compact_disk(disk_server, fake_disk):
    is_error, text = call_tool(disk_server, "yandex_disk_get_disk_info")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "total_space": 32212254720,
        "used_space": 10737418240,
        "trash_size": 536870912,
        "free_space": 21474836480,
        "system_folders": {"applications": "disk:/Приложения", "downloads": "disk:/Загрузки"},
        "user": {
            "login": "test-user",
            "display_name": "Тестовый Пользователь",
            "uid": 1130000000000001,
        },
        "unlimited_autoupload_enabled": False,
        "max_file_size": 1073741824,
    }
    request = fake_disk.requests[-1]
    assert request.path == f"{API_PREFIX}/"
    assert request.query == {}
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["user-agent"] == USER_AGENT


def test_list_returns_compact_page(disk_server, fake_disk):
    is_error, text = call_tool(disk_server, "yandex_disk_list")
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {
        "path": "disk:/",
        "count": 3,
        "total": 3,
        "limit": 20,
        "offset": 0,
        "items": [
            COMPACT_DOCUMENTS_DIR,
            COMPACT_PHOTO,
            {
                "path": "disk:/отчет 2026.pdf",
                "name": "отчет 2026.pdf",
                "type": "file",
                "size": 120000,
                "created": CREATED,
                "modified": MODIFIED,
                "mime_type": "application/pdf",
                "media_type": "document",
                "md5": "9a1b2c3d4e5f60718293a4b5c6d7e8f9",
            },
        ],
    }
    request = fake_disk.requests[-1]
    assert request.path == f"{API_PREFIX}/resources"
    assert request.query == {"path": "disk:/", "limit": "20"}
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_list_reports_next_offset(disk_server, fake_disk):
    is_error, text = call_tool(disk_server, "yandex_disk_list", {"limit": 2})
    assert is_error is False
    data = json.loads(text)
    assert data["count"] == 2
    assert data["total"] == 3
    assert data["limit"] == 2
    assert data["offset"] == 0
    assert data["next_offset"] == 2
    assert [item["name"] for item in data["items"]] == ["Документы", "фото.png"]
    assert fake_disk.requests[-1].query == {"path": "disk:/", "limit": "2"}


def test_list_with_path_limit_and_offset(disk_server, fake_disk):
    is_error, text = call_tool(
        disk_server,
        "yandex_disk_list",
        {"path": "disk:/Документы", "limit": 1, "offset": 1},
    )
    assert is_error is False
    assert json.loads(text) == {
        "path": "disk:/Документы",
        "count": 1,
        "total": 2,
        "limit": 1,
        "offset": 1,
        "items": [
            {
                "path": "disk:/Документы/смета.xlsx",
                "name": "смета.xlsx",
                "type": "file",
                "size": 23456,
                "created": CREATED,
                "modified": MODIFIED,
                "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "media_type": "spreadsheet",
                "md5": "ffeeddccbbaa00998877665544332211",
            }
        ],
    }
    request = fake_disk.requests[-1]
    assert request.query == {"path": "disk:/Документы", "limit": "1", "offset": "1"}
    assert request.raw_query.isascii()


def test_list_empty_folder_returns_zero_items(disk_server, fake_disk):
    is_error, text = call_tool(disk_server, "yandex_disk_list", {"path": "disk:/Пустая"})
    assert is_error is False
    assert json.loads(text) == {"path": "disk:/Пустая", "count": 0, "offset": 0, "items": []}
    assert fake_disk.requests[-1].query == {"path": "disk:/Пустая", "limit": "20"}


def test_get_resource_meta_returns_file_metadata(disk_server, fake_disk):
    is_error, text = call_tool(disk_server, "yandex_disk_get_resource_meta", {"path": "disk:/фото.png"})
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == COMPACT_PHOTO
    request = fake_disk.requests[-1]
    assert request.path == f"{API_PREFIX}/resources"
    assert request.query == {"path": "disk:/фото.png"}


def test_get_resource_meta_folder_omits_embedded(disk_server, fake_disk):
    is_error, text = call_tool(disk_server, "yandex_disk_get_resource_meta", {"path": "disk:/Документы"})
    assert is_error is False
    assert json.loads(text) == {**COMPACT_DOCUMENTS_DIR, "custom_properties": {"client:type": "archive"}}
    assert fake_disk.requests[-1].query == {"path": "disk:/Документы"}


def test_get_download_link_returns_only_link_fields_without_downloading(disk_server, fake_disk):
    is_error, text = call_tool(
        disk_server,
        "yandex_disk_get_download_link",
        {"path": "disk:/фото.png"},
    )
    assert is_error is False
    assert TEST_TOKEN not in text
    assert json.loads(text) == {"href": DOWNLOAD_HREF, "method": "GET", "templated": False}
    assert len(fake_disk.requests) == 1
    request = fake_disk.requests[0]
    assert request.path == f"{API_PREFIX}/resources/download"
    assert request.query == {"path": "disk:/фото.png"}


def test_tool_surfaces_authorization_error_without_token(fake_disk):
    fake_disk.override(
        "/",
        status=401,
        body=json.dumps(
            {
                "message": f"Не авторизован. Токен {TEST_TOKEN}",
                "description": "Unauthorized",
                "error": "UnauthorizedError",
            },
            ensure_ascii=False,
        ),
    )
    client = YandexDiskClient(token=TEST_TOKEN, api_base=fake_disk.base_url)
    try:
        server = build_server(lambda: client)
        is_error, text = call_tool(server, "yandex_disk_get_disk_info")
    finally:
        client.close()
    assert is_error is True
    assert TEST_TOKEN not in text
    assert text == (
        "Yandex Disk API error 401: UnauthorizedError: Не авторизован. Токен *** "
        "(check YANDEX_DISK_TOKEN: the OAuth token is missing, expired or invalid)"
    )


def test_tool_surfaces_not_found_error(disk_server):
    is_error, text = call_tool(
        disk_server,
        "yandex_disk_get_resource_meta",
        {"path": "disk:/missing.txt"},
    )
    assert is_error is True
    assert text == (
        "Yandex Disk API error 404: DiskNotFoundError: Не удалось найти запрошенный ресурс. "
        "(check the path and YANDEX_DISK_API_BASE: the resource was not found)"
    )


@pytest.mark.parametrize(
    "arguments",
    [
        {"limit": 0},
        {"limit": 101},
        {"limit": "many"},
        {"offset": -1},
        {"offset": "first"},
        {"path": ""},
        {"path": "x" * 1025},
    ],
)
def test_list_rejects_invalid_arguments(disk_server, fake_disk, arguments):
    is_error, text = call_tool(disk_server, "yandex_disk_list", arguments)
    assert is_error is True
    assert text
    assert fake_disk.requests == []


@pytest.mark.parametrize("tool", ["yandex_disk_get_resource_meta", "yandex_disk_get_download_link"])
@pytest.mark.parametrize("arguments", [{}, {"path": ""}, {"path": "x" * 1025}])
def test_meta_and_download_require_valid_path(disk_server, fake_disk, tool, arguments):
    is_error, text = call_tool(disk_server, tool, arguments)
    assert is_error is True
    assert text
    assert fake_disk.requests == []


def test_missing_token_fails_clearly_on_tool_call(monkeypatch, fake_disk):
    monkeypatch.delenv("YANDEX_DISK_TOKEN", raising=False)
    monkeypatch.delenv("YANDEX_DISK_API_BASE", raising=False)
    server = build_server()
    assert {tool.name for tool in list_tools(server)} == ALL_TOOLS
    is_error, text = call_tool(server, "yandex_disk_get_disk_info")
    assert is_error is True
    assert "Environment variable YANDEX_DISK_TOKEN is not set" in text
    assert fake_disk.requests == []


def test_default_server_reads_env_and_api_base(fake_disk, monkeypatch):
    monkeypatch.setenv("YANDEX_DISK_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("YANDEX_DISK_API_BASE", fake_disk.base_url)
    server = build_server()
    is_error, text = call_tool(server, "yandex_disk_get_disk_info")
    assert is_error is False
    assert json.loads(text)["total_space"] == DISK_INFO["total_space"]
    request = fake_disk.requests[-1]
    assert request.path == f"{API_PREFIX}/"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
