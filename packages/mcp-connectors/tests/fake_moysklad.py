"""Loopback fake of the MoySklad JSON API 1.2 used by the offline tests."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

TEST_TOKEN = "test-moysklad-access-token-a1b2c3d4e5f6"
API_PREFIX = "/api/remap/1.2"
EMPLOYEE_ID = "5bf6430e-204c-11ec-c0a8-300d00000042"

EMPLOYEE: dict[str, Any] = {
    "id": EMPLOYEE_ID,
    "accountId": "59de7a4b-204c-11ec-c0a8-300e00000002",
    "name": "Администратор",
    "fullName": "Администратор Тестовый",
    "shortFio": "Администратор",
    "uid": "admin@test",
    "email": "admin@example.invalid",
    "position": "Руководитель",
    "archived": False,
    "permissions": {"product": {"view": "ALL", "create": "ALL", "update": "ALL", "delete": "ALL"}},
}

PRODUCTS: list[dict[str, Any]] = [
    {
        "id": "product-1",
        "name": "Футболка базовая",
        "code": "SKU-001",
        "article": "TS-001",
        "externalCode": "ext-1",
        "archived": False,
        "uom": {"meta": {"href": "https://api.moysklad.ru/api/remap/1.2/entity/uom/1", "type": "uom", "mediaType": "application/json"}},
    },
    {
        "id": "product-2",
        "name": "Кружка керамическая",
        "code": "SKU-002",
        "article": "MUG-002",
        "archived": False,
    },
    {
        "id": "product-3",
        "name": "Футболка премиум",
        "code": "SKU-003",
        "article": "TS-003",
        "archived": True,
    },
]

STOCK_ROWS: list[dict[str, Any]] = [
    {
        "id": "product-1",
        "name": "Футболка базовая",
        "code": "SKU-001",
        "article": "TS-001",
        "archived": False,
        "stock": 120,
        "reserve": 15,
        "inTransit": 40,
        "stockDays": 12,
        "uom": {"name": "шт"},
    },
    {
        "id": "product-2",
        "name": "Кружка керамическая",
        "code": "SKU-002",
        "article": "MUG-002",
        "archived": False,
        "stock": 8,
        "reserve": 0,
        "inTransit": 0,
        "stockDays": 3,
        "uom": {"name": "шт"},
    },
    {
        "id": "product-3",
        "name": "Футболка премиум",
        "code": "SKU-003",
        "article": "TS-003",
        "archived": True,
        "stock": 0,
        "reserve": 0,
        "inTransit": 0,
        "stockDays": 0,
    },
]

COUNTERPARTIES: list[dict[str, Any]] = [
    {
        "id": "counterparty-1",
        "name": 'ООО "Ромашка"',
        "code": "C-001",
        "companyType": "legal",
        "email": "sales@romashka.example",
        "phone": "+7 495 000-00-01",
        "inn": "7700000001",
        "archived": False,
    },
    {
        "id": "counterparty-2",
        "name": "ИП Петров",
        "code": "C-002",
        "companyType": "entrepreneur",
        "email": "petrov@example.invalid",
        "inn": "770000000002",
        "archived": False,
    },
    {
        "id": "counterparty-3",
        "name": "Сидоров Иван",
        "companyType": "individual",
        "archived": True,
    },
]


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]


class FakeMoySkladServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the MoySklad JSON API 1.2 shape."""

    def __init__(self, token: str = TEST_TOKEN) -> None:
        self.token = token
        self.employee: dict[str, Any] = dict(EMPLOYEE)
        self.products: list[dict[str, Any]] = [dict(product) for product in PRODUCTS]
        self.stock_rows: list[dict[str, Any]] = [dict(row) for row in STOCK_ROWS]
        self.counterparties: list[dict[str, Any]] = [dict(item) for item in COUNTERPARTIES]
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

    def start(self) -> FakeMoySkladServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeMoySkladServer:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(self, path: str, *, status: int, body: str) -> None:
        """Return a raw body for one API-relative path, for example /entity/product."""
        self.overrides[path] = (status, body)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str]:
        return status, json.dumps(payload, ensure_ascii=False)

    @classmethod
    def _error(cls, status: int, message: str, *, code: int | None = None) -> tuple[int, str]:
        error: dict[str, Any] = {
            "error": message,
            "moreInfo": "https://dev.moysklad.ru/doc/api/remap/1.2/",
        }
        if code is not None:
            error["code"] = code
        return cls._json({"errors": [error]}, status)

    def handle(self, http_method: str, raw_path: str, headers: dict[str, str]) -> tuple[int, str]:
        parts = urlsplit(raw_path)
        path = parts.path
        query = {key: values[-1] for key, values in parse_qs(parts.query, keep_blank_values=True).items()}
        with self._lock:
            self.requests.append(RecordedRequest(http_method, path, query, headers))
        if not path.startswith(API_PREFIX + "/"):
            return self._error(404, "Resource not found")
        relative = path[len(API_PREFIX):].rstrip("/")
        if "gzip" not in headers.get("accept-encoding", "").lower():
            return 415, ""
        if headers.get("authorization") != f"Bearer {self.token}":
            return self._error(401, "Ошибка аутентификации: неверный токен", code=1056)
        if http_method != "GET":
            return self._error(405, "Method not allowed")
        with self._lock:
            override = self.overrides.get(relative)
        if override is not None:
            return override
        if relative == "/context/employee":
            return self._json(dict(self.employee))
        if relative == "/entity/product":
            return self._page(relative, self.products, query, ("name", "code", "article"))
        if relative == "/report/stock/all":
            return self._page(relative, self.stock_rows, query, ("name", "code", "article"))
        if relative == "/entity/counterparty":
            return self._page(relative, self.counterparties, query, ("name", "code", "email", "phone", "inn"))
        return self._error(404, "Resource not found")

    def _page(
        self,
        relative: str,
        rows: list[dict[str, Any]],
        query: dict[str, str],
        search_fields: tuple[str, ...],
    ) -> tuple[int, str]:
        try:
            limit = int(query.get("limit", "25"))
            offset = int(query.get("offset", "0"))
        except ValueError:
            return self._error(412, "Один или несколько параметров запроса указаны неверно")
        if not 1 <= limit <= 1000 or offset < 0:
            return self._error(412, "Один или несколько параметров запроса указаны неверно")
        filtered = list(rows)
        search = query.get("search")
        if search:
            needle = search.lower()
            filtered = [
                row
                for row in filtered
                if any(needle in str(row.get(field, "")).lower() for field in search_fields)
            ]
        page = filtered[offset : offset + limit]
        payload = {
            "context": {
                "employee": {"meta": {"href": f"{self.base_url}/context/employee", "type": "employee"}},
            },
            "meta": {
                "href": f"{self.base_url}{relative}",
                "type": relative.rsplit("/", 1)[-1],
                "mediaType": "application/json",
                "size": len(filtered),
                "limit": limit,
                "offset": offset,
            },
            "rows": page,
        }
        return self._json(payload)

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
