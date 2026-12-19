from __future__ import annotations

import json
import socket
from urllib.parse import parse_qs, urlsplit

import pytest

from fake_yandex_disk import (
    API_PREFIX,
    CREATED,
    DISK_INFO,
    DOWNLOAD_HREF,
    FILES,
    MODIFIED,
    TEST_TOKEN,
    FakeYandexDiskServer,
)
from agentsfera_mcp.runtime import USER_AGENT, ConfigError, ConnectorError
from agentsfera_mcp.yandex_disk.client import (
    API_BASE_ENV,
    DEFAULT_API_BASE,
    DEFAULT_LIST_LIMIT,
    DEFAULT_ROOT_PATH,
    MAX_LIST_LIMIT,
    TOKEN_ENV,
    YandexDiskClient,
)


@pytest.fixture
def fake_disk():
    with FakeYandexDiskServer(TEST_TOKEN) as server:
        yield server


def make_client(server: FakeYandexDiskServer, **kwargs) -> YandexDiskClient:
    return YandexDiskClient(token=TEST_TOKEN, api_base=server.base_url, **kwargs)


def test_get_disk_info_calls_root_with_oauth_header(fake_disk):
    client = make_client(fake_disk)
    try:
        info = client.get_disk_info()
    finally:
        client.close()
    assert info["total_space"] == DISK_INFO["total_space"]
    assert info["system_folders"]["downloads"] == "disk:/Загрузки"
    assert len(fake_disk.requests) == 1
    request = fake_disk.requests[0]
    assert request.http_method == "GET"
    assert request.path == f"{API_PREFIX}/"
    assert request.query == {}
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == USER_AGENT
    assert TEST_TOKEN not in request.raw_query


def test_list_resources_defaults_to_root_path_and_sends_limit(fake_disk):
    client = make_client(fake_disk)
    try:
        payload = client.list_resources()
    finally:
        client.close()
    items = payload["_embedded"]["items"]
    assert [item["name"] for item in items] == ["Документы", "фото.png", "отчет 2026.pdf"]
    assert payload["_embedded"]["total"] == 3
    assert payload["_embedded"]["limit"] == DEFAULT_LIST_LIMIT
    assert payload["_embedded"]["offset"] == 0
    request = fake_disk.requests[-1]
    assert request.path == f"{API_PREFIX}/resources"
    assert request.query == {"path": "disk:/", "limit": "20"}
    assert "offset" not in request.query
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_list_resources_sends_path_limit_offset_and_encodes_query(fake_disk):
    client = make_client(fake_disk)
    try:
        payload = client.list_resources(path="disk:/Документы", limit=1, offset=1)
    finally:
        client.close()
    assert [item["name"] for item in payload["_embedded"]["items"]] == ["смета.xlsx"]
    assert payload["_embedded"]["total"] == 2
    request = fake_disk.requests[-1]
    assert request.path == f"{API_PREFIX}/resources"
    assert request.query == {"path": "disk:/Документы", "limit": "1", "offset": "1"}
    assert request.raw_query.isascii()
    assert " " not in request.raw_query
    assert "%D0" in request.raw_query.upper()
    assert parse_qs(request.raw_query)["path"] == ["disk:/Документы"]


def test_get_resource_meta_sends_only_path_and_encodes_cyrillic(fake_disk):
    client = make_client(fake_disk)
    try:
        payload = client.get_resource_meta("disk:/отчет 2026.pdf")
    finally:
        client.close()
    assert payload["type"] == "file"
    assert payload["name"] == "отчет 2026.pdf"
    request = fake_disk.requests[-1]
    assert request.path == f"{API_PREFIX}/resources"
    assert request.query == {"path": "disk:/отчет 2026.pdf"}
    assert "limit" not in request.query
    assert "offset" not in request.query
    assert request.raw_query.isascii()
    assert " " not in request.raw_query
    assert parse_qs(request.raw_query)["path"] == ["disk:/отчет 2026.pdf"]


def test_get_download_link_returns_href_without_fetching_it(fake_disk):
    client = make_client(fake_disk)
    try:
        link = client.get_download_link("disk:/фото.png")
    finally:
        client.close()
    assert link == {"href": DOWNLOAD_HREF, "method": "GET", "templated": False}
    assert len(fake_disk.requests) == 1
    request = fake_disk.requests[0]
    assert request.path == f"{API_PREFIX}/resources/download"
    assert request.query == {"path": "disk:/фото.png"}
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_empty_folder_without_embedded_is_accepted(fake_disk):
    client = make_client(fake_disk)
    try:
        payload = client.list_resources(path="disk:/Пустая")
    finally:
        client.close()
    assert payload["type"] == "dir"
    assert "_embedded" not in payload
    assert fake_disk.requests[-1].query == {"path": "disk:/Пустая", "limit": "20"}


def test_authorization_error_is_actionable_and_redacts_token(fake_disk):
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
    client = make_client(fake_disk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_disk_info()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "Yandex Disk API error 401: UnauthorizedError: Не авторизован. Токен *** "
        "(check YANDEX_DISK_TOKEN: the OAuth token is missing, expired or invalid)"
    )
    assert TEST_TOKEN not in message


def test_not_found_error_uses_description(fake_disk):
    fake_disk.override(
        "/resources",
        status=404,
        body=json.dumps(
            {"error": "DiskNotFoundError", "description": "Не удалось найти запрошенный ресурс."},
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_disk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_resource_meta("disk:/missing.txt")
    finally:
        client.close()
    assert str(excinfo.value) == (
        "Yandex Disk API error 404: DiskNotFoundError: Не удалось найти запрошенный ресурс. "
        "(check the path and YANDEX_DISK_API_BASE: the resource was not found)"
    )


def test_forbidden_error_has_hint_and_redacts_token(fake_disk):
    fake_disk.override(
        "/resources",
        status=403,
        body=json.dumps(
            {
                "message": f"Доступ запрещён для токена {TEST_TOKEN}",
                "description": "Forbidden",
                "error": "ForbiddenError",
            },
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_disk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_resources()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "Yandex Disk API error 403: ForbiddenError: Доступ запрещён для токена *** "
        "(the token has no access to this resource; Yandex Disk OAuth apps need the cloud_api:disk.read scope)"
    )
    assert TEST_TOKEN not in message


def test_rate_limit_error_has_hint(fake_disk):
    fake_disk.override(
        "/resources",
        status=429,
        body=json.dumps(
            {"message": "Слишком много запросов", "description": "Too many requests", "error": "TooManyRequestsError"},
            ensure_ascii=False,
        ),
    )
    client = make_client(fake_disk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.list_resources()
    finally:
        client.close()
    assert str(excinfo.value) == (
        "Yandex Disk API error 429: TooManyRequestsError: Слишком много запросов "
        "(Yandex Disk rate limit exceeded; wait and retry later)"
    )


def test_non_json_server_error_is_actionable(fake_disk):
    fake_disk.override("/", status=502, body="<html>Bad Gateway</html>")
    client = make_client(fake_disk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_disk_info()
    finally:
        client.close()
    message = str(excinfo.value)
    assert message == (
        "Yandex Disk API error 502: unexpected non-JSON response (Bad Gateway) "
        "(Yandex Disk service error; retry later)"
    )
    assert TEST_TOKEN not in message


def test_non_json_success_response_is_reported(fake_disk):
    fake_disk.override("/", status=200, body="<html>OK</html>")
    client = make_client(fake_disk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_disk_info()
    finally:
        client.close()
    assert str(excinfo.value) == "Yandex Disk API error 200: unexpected non-JSON response (OK)"


def test_non_object_success_response_is_reported(fake_disk):
    fake_disk.override("/", status=200, body="[]")
    client = make_client(fake_disk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_disk_info()
    finally:
        client.close()
    assert str(excinfo.value) == "Yandex Disk API error 200: unexpected response without a JSON object (OK)"


@pytest.mark.parametrize(
    ("path", "body", "call", "expected"),
    [
        (
            "/",
            {"total_space": "many", "used_space": 1, "trash_size": 0},
            lambda client: client.get_disk_info(),
            "Yandex Disk API returned an unexpected / response",
        ),
        (
            "/resources",
            {"path": "disk:/x", "type": "file"},
            lambda client: client.list_resources(),
            "Yandex Disk API returned an unexpected /resources response",
        ),
        (
            "/resources",
            {"path": "disk:/", "type": "dir", "_embedded": "nope"},
            lambda client: client.list_resources(),
            "Yandex Disk API returned an unexpected /resources response",
        ),
        (
            "/resources",
            {"path": "disk:/", "type": "dir", "_embedded": {"items": [{"path": "disk:/a"}, "not-a-dict"]}},
            lambda client: client.list_resources(),
            "Yandex Disk API returned an unexpected /resources response",
        ),
        (
            "/resources",
            {"path": "disk:/x"},
            lambda client: client.get_resource_meta("disk:/x"),
            "Yandex Disk API returned an unexpected /resources response",
        ),
        (
            "/resources/download",
            {"method": "GET"},
            lambda client: client.get_download_link("disk:/фото.png"),
            "Yandex Disk API returned an unexpected /resources/download response",
        ),
    ],
)
def test_unexpected_result_shapes_are_reported(fake_disk, path, body, call, expected):
    fake_disk.override(path, status=200, body=json.dumps(body, ensure_ascii=False))
    client = make_client(fake_disk)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            call(client)
    finally:
        client.close()
    assert str(excinfo.value) == expected


def test_network_error_on_refused_connection_redacts_token():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    api_base = f"http://127.0.0.1:{port}/v1/disk"
    client = YandexDiskClient(token=TEST_TOKEN, api_base=api_base)
    try:
        with pytest.raises(ConnectorError) as excinfo:
            client.get_disk_info()
    finally:
        client.close()
    message = str(excinfo.value)
    assert TEST_TOKEN not in message
    assert f"Could not connect to Yandex Disk API at {api_base} while calling /" in message


def test_from_env_requires_token(monkeypatch):
    monkeypatch.delenv(TOKEN_ENV, raising=False)
    with pytest.raises(ConfigError) as excinfo:
        YandexDiskClient.from_env()
    message = str(excinfo.value)
    assert "Environment variable YANDEX_DISK_TOKEN is not set" in message
    assert "OAuth app" in message


def test_from_env_uses_token_and_api_base_override(fake_disk, monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, TEST_TOKEN)
    monkeypatch.setenv(API_BASE_ENV, fake_disk.base_url)
    client = YandexDiskClient.from_env()
    try:
        info = client.get_disk_info()
    finally:
        client.close()
    assert info["used_space"] == DISK_INFO["used_space"]
    request = fake_disk.requests[-1]
    assert request.path == f"{API_PREFIX}/"
    assert request.headers["authorization"] == f"OAuth {TEST_TOKEN}"


def test_api_base_trailing_slash_is_stripped(fake_disk):
    client = YandexDiskClient(token=TEST_TOKEN, api_base=fake_disk.base_url + "/")
    try:
        assert client.get_disk_info()["total_space"] == DISK_INFO["total_space"]
    finally:
        client.close()
    assert fake_disk.requests[-1].path == f"{API_PREFIX}/"


def test_defaults_are_verified_official_values():
    assert DEFAULT_API_BASE == "https://cloud-api.yandex.net/v1/disk"
    assert TOKEN_ENV == "YANDEX_DISK_TOKEN"
    assert API_BASE_ENV == "YANDEX_DISK_API_BASE"
    assert DEFAULT_ROOT_PATH == "disk:/"
    assert DEFAULT_LIST_LIMIT == 20
    assert MAX_LIST_LIMIT == 100


def test_blank_token_is_rejected():
    with pytest.raises(ConfigError) as excinfo:
        YandexDiskClient(token="   ")
    assert "YANDEX_DISK_TOKEN" in str(excinfo.value)


def test_fixture_files_keep_expected_shapes():
    photo = FILES["disk:/фото.png"]
    assert photo["modified"] == MODIFIED
    assert photo["created"] == CREATED
    assert FILES["disk:/отчет 2026.pdf"]["size"] == 120000
