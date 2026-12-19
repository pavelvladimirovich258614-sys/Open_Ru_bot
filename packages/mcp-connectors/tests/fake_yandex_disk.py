"""Loopback fake of the Yandex Disk REST API used by the offline tests."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

TEST_TOKEN = "yandex-disk-test-oauth-token-a1b2c3d4e5f6"
API_PREFIX = "/v1/disk"
DOWNLOAD_HREF = "https://downloader.dst.yandex.ru/disk/test-download-hash/photo.png?disposition=attachment"
CREATED = "2025-01-10T09:00:00+03:00"
MODIFIED = "2026-02-15T18:30:00+03:00"

DISK_INFO: dict[str, Any] = {
    "total_space": 32212254720,
    "used_space": 10737418240,
    "trash_size": 536870912,
    "system_folders": {"applications": "disk:/Приложения", "downloads": "disk:/Загрузки"},
    "user": {
        "login": "test-user",
        "display_name": "Тестовый Пользователь",
        "uid": 1130000000000001,
        "country": "ru",
    },
    "unlimited_autoupload_enabled": False,
    "max_file_size": 1073741824,
    "revision": 1700000000123456,
    "is_paid": True,
    "paid": True,
}

PHOTO: dict[str, Any] = {
    "path": "disk:/фото.png",
    "name": "фото.png",
    "type": "file",
    "size": 34567,
    "mime_type": "image/png",
    "media_type": "image",
    "md5": "4334dc6379c8f95ddf11b9508cfea271",
    "created": CREATED,
    "modified": MODIFIED,
    "preview": "https://downloader.disk.yandex.ru/preview/abc/photo.png",
    "antivirus_status": "clean",
    "comment_ids": {"public_resource": "123", "private_resource": "456"},
    "revision": 1700000000222333,
}

REPORT: dict[str, Any] = {
    "path": "disk:/отчет 2026.pdf",
    "name": "отчет 2026.pdf",
    "type": "file",
    "size": 120000,
    "mime_type": "application/pdf",
    "media_type": "document",
    "md5": "9a1b2c3d4e5f60718293a4b5c6d7e8f9",
    "created": CREATED,
    "modified": MODIFIED,
}

CONTRACT: dict[str, Any] = {
    "path": "disk:/Документы/договор.docx",
    "name": "договор.docx",
    "type": "file",
    "size": 54321,
    "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "media_type": "document",
    "md5": "11223344556677889900aabbccddeeff",
    "created": CREATED,
    "modified": MODIFIED,
}

ESTIMATE: dict[str, Any] = {
    "path": "disk:/Документы/смета.xlsx",
    "name": "смета.xlsx",
    "type": "file",
    "size": 23456,
    "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "media_type": "spreadsheet",
    "md5": "ffeeddccbbaa00998877665544332211",
    "created": CREATED,
    "modified": MODIFIED,
}

DOCUMENTS_DIR: dict[str, Any] = {
    "path": "disk:/Документы",
    "name": "Документы",
    "type": "dir",
    "created": CREATED,
    "modified": MODIFIED,
    "custom_properties": {"client:type": "archive"},
}

EMPTY_DIR: dict[str, Any] = {
    "path": "disk:/Пустая",
    "name": "Пустая",
    "type": "dir",
    "created": CREATED,
    "modified": MODIFIED,
}

FOLDERS: dict[str, tuple[dict[str, Any], list[dict[str, Any]]]] = {
    "disk:/": (
        {"path": "disk:/", "name": "disk", "type": "dir", "created": CREATED, "modified": MODIFIED},
        [DOCUMENTS_DIR, PHOTO, REPORT],
    ),
    "disk:/Документы": (DOCUMENTS_DIR, [CONTRACT, ESTIMATE]),
    "disk:/Пустая": (EMPTY_DIR, []),
}

FILES: dict[str, dict[str, Any]] = {
    item["path"]: item for item in (PHOTO, REPORT, CONTRACT, ESTIMATE)
}


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    raw_query: str
    query: dict[str, str]
    headers: dict[str, str]


class FakeYandexDiskServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the Yandex Disk REST API shape."""

    def __init__(self, token: str = TEST_TOKEN) -> None:
        self.token = token
        self.requests: list[RecordedRequest] = []
        self.overrides: dict[str, tuple[int, str]] = {}
        self._lock = threading.Lock()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._make_handler())
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            kwargs={"poll_interval": 0.02},
            daemon=True,
        )

    @property
    def base_url(self) -> str:
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}{API_PREFIX}"

    def start(self) -> FakeYandexDiskServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeYandexDiskServer:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(self, path: str, *, status: int, body: str) -> None:
        """Return a raw body for one API-relative path, for example /resources or /."""
        self.overrides[path] = (status, body)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str]:
        return status, json.dumps(payload, ensure_ascii=False)

    @staticmethod
    def _error(status: int, *, error: str, description: str, message: str | None = None) -> tuple[int, str]:
        payload: dict[str, Any] = {"error": error, "description": description}
        if message is not None:
            payload["message"] = message
        return status, json.dumps(payload, ensure_ascii=False)

    def handle(self, http_method: str, raw_path: str, headers: dict[str, str]) -> tuple[int, str]:
        parts = urlsplit(raw_path)
        path = parts.path
        raw_query = parts.query
        query = {key: values[-1] for key, values in parse_qs(raw_query, keep_blank_values=True).items()}
        with self._lock:
            self.requests.append(RecordedRequest(http_method, path, raw_query, query, headers))
        if not path.startswith(API_PREFIX + "/"):
            return self._error(404, error="DiskNotFoundError", description="Не удалось найти запрошенный ресурс.")
        relative = path[len(API_PREFIX):]
        if headers.get("authorization") != f"OAuth {self.token}":
            return self._error(
                401,
                error="UnauthorizedError",
                description="Unauthorized",
                message="Не авторизован.",
            )
        if http_method != "GET":
            return self._error(405, error="MethodNotAllowedError", description="Method not allowed")
        with self._lock:
            override = self.overrides.get(relative)
        if override is not None:
            return override
        if relative == "/":
            return self._json(dict(DISK_INFO))
        if relative == "/resources":
            return self._resources(query)
        if relative == "/resources/download":
            return self._download(query)
        return self._error(404, error="DiskNotFoundError", description="Не удалось найти запрошенный ресурс.")

    def _resources(self, query: dict[str, str]) -> tuple[int, str]:
        target = query.get("path")
        if not target:
            return self._error(
                400,
                error="InvalidRequestError",
                description="Missing required parameter path",
                message="Не указан обязательный параметр path",
            )
        try:
            limit = int(query.get("limit", "20"))
            offset = int(query.get("offset", "0"))
        except ValueError:
            return self._error(400, error="InvalidRequestError", description="Invalid limit or offset")
        if limit < 1 or offset < 0:
            return self._error(400, error="InvalidRequestError", description="Invalid limit or offset")
        if target in FOLDERS:
            folder, children = FOLDERS[target]
            if not children:
                return self._json(dict(folder))
            page = children[offset : offset + limit]
            payload = dict(folder)
            payload["_embedded"] = {
                "sort": "",
                "path": folder["path"],
                "items": [dict(item) for item in page],
                "limit": limit,
                "offset": offset,
                "total": len(children),
            }
            return self._json(payload)
        if target in FILES:
            return self._json(dict(FILES[target]))
        return self._error(404, error="DiskNotFoundError", description="Не удалось найти запрошенный ресурс.")

    def _download(self, query: dict[str, str]) -> tuple[int, str]:
        target = query.get("path")
        if not target:
            return self._error(
                400,
                error="InvalidRequestError",
                description="Missing required parameter path",
                message="Не указан обязательный параметр path",
            )
        if target not in FILES:
            return self._error(404, error="DiskNotFoundError", description="Не удалось найти запрошенный ресурс.")
        return self._json({"href": DOWNLOAD_HREF, "method": "GET", "templated": False})

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _respond(self, status: int, body: str) -> None:
                data = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _collect_headers(self) -> dict[str, str]:
                return {key.lower(): value for key, value in self.headers.items()}

            def do_GET(self) -> None:
                status, body = fake.handle("GET", self.path, self._collect_headers())
                self._respond(status, body)

            def do_POST(self) -> None:
                status, body = fake.handle("POST", self.path, self._collect_headers())
                self._respond(status, body)

            def log_message(self, format: str, *args: Any) -> None:
                return

        return Handler
