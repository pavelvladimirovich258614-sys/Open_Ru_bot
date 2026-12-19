"""Loopback fake of the amoCRM API v4 used by the offline tests."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

TEST_TOKEN = "test-amocrm-access-token-a1b2c3d4e5f6"
API_PREFIX = "/api/v4"

ACCOUNT: dict[str, Any] = {
    "id": 31123456,
    "name": "Ромашка",
    "subdomain": "romashka",
    "current_user_id": 581651,
    "country": "RU",
    "customers_mode": "segments",
    "is_unsorted_on": True,
    "is_loss_reason_enabled": True,
    "is_technical_account": False,
    "version": 16,
    "_links": {"self": {"href": "https://example.amocrm.ru/api/v4/account"}},
}

LEADS: list[dict[str, Any]] = [
    {
        "id": 19619,
        "name": "Сделка для примера",
        "price": 46333,
        "responsible_user_id": 123321,
        "group_id": 625,
        "status_id": 142,
        "pipeline_id": 1300,
        "loss_reason_id": None,
        "source_id": None,
        "created_by": 321123,
        "updated_by": 321123,
        "created_at": 1453279607,
        "updated_at": 1502193501,
        "closed_at": None,
        "is_deleted": False,
        "account_id": 31123456,
        "_embedded": {"tags": [{"id": 100667, "name": "важно", "color": None}], "companies": []},
    },
    {
        "id": 14460,
        "name": "Сделка для примера 2",
        "price": 655,
        "responsible_user_id": 123321,
        "group_id": 625,
        "status_id": 143,
        "pipeline_id": 1300,
        "loss_reason_id": 4203748,
        "source_id": None,
        "created_by": 321123,
        "updated_by": 321123,
        "created_at": 1585299171,
        "updated_at": 1590683337,
        "closed_at": 1590683337,
        "is_deleted": False,
        "account_id": 31123456,
        "_embedded": {"tags": [], "companies": []},
    },
    {
        "id": 20001,
        "name": "Внедрение CRM",
        "price": 120000,
        "responsible_user_id": 504141,
        "group_id": 0,
        "status_id": 32392159,
        "pipeline_id": 3177727,
        "loss_reason_id": None,
        "source_id": 1876532,
        "created_by": 504141,
        "updated_by": 504141,
        "created_at": 1700000000,
        "updated_at": 1700003600,
        "closed_at": None,
        "is_deleted": False,
        "account_id": 31123456,
        "_embedded": {"tags": [{"id": 100668, "name": "внедрение", "color": "#99ccff"}], "companies": []},
    },
]

PIPELINES: list[dict[str, Any]] = [
    {
        "id": 3177727,
        "name": "Воронка",
        "sort": 1,
        "is_main": True,
        "is_unsorted_on": True,
        "is_archive": False,
        "account_id": 31123456,
        "_embedded": {
            "statuses": [
                {"id": 32392159, "name": "Первичный контакт", "sort": 20, "is_editable": True, "pipeline_id": 3177727, "color": "#99ccff", "type": 0},
                {"id": 142, "name": "Успешно реализовано", "sort": 10000, "is_editable": False, "pipeline_id": 3177727, "color": "#CCFF66", "type": 0},
                {"id": 143, "name": "Закрыто и не реализовано", "sort": 11000, "is_editable": False, "pipeline_id": 3177727, "color": "#D5D8DB", "type": 0},
            ]
        },
    },
    {
        "id": 1300,
        "name": "Партнёры",
        "sort": 2,
        "is_main": False,
        "is_unsorted_on": False,
        "is_archive": True,
        "account_id": 31123456,
        "_embedded": {
            "statuses": [
                {"id": 142, "name": "Успешно реализовано", "sort": 10000, "is_editable": False, "pipeline_id": 1300, "color": "#CCFF66", "type": 0},
            ]
        },
    },
]

CONTACTS: list[dict[str, Any]] = [
    {
        "id": 7143599,
        "name": "Иван Иванов",
        "first_name": "Иван",
        "last_name": "Иванов",
        "responsible_user_id": 504141,
        "group_id": 0,
        "created_at": 1585758065,
        "updated_at": 1585758065,
        "account_id": 31123456,
        "_embedded": {"tags": [], "companies": [{"id": 10971463}]},
    },
    {
        "id": 7143600,
        "name": "Мария Петрова",
        "first_name": "Мария",
        "last_name": "Петрова",
        "responsible_user_id": 504141,
        "group_id": 0,
        "created_at": 1586359590,
        "updated_at": 1586359590,
        "account_id": 31123456,
        "_embedded": {"tags": [], "companies": []},
    },
    {
        "id": 7143601,
        "name": "ООО Ромашка",
        "first_name": "",
        "last_name": "",
        "responsible_user_id": 123321,
        "group_id": 625,
        "created_at": 1700000100,
        "updated_at": 1700000200,
        "account_id": 31123456,
        "_embedded": {"tags": [], "companies": [{"id": 10971464}]},
    },
]

_TITLES = {
    400: "Bad Request",
    401: "Unauthorized",
    402: "Payment Required",
    403: "Forbidden",
    404: "Not Found",
    405: "Method Not Allowed",
    429: "Too Many Requests",
}


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    body: str


@dataclass
class Override:
    status: int
    body: str
    content_type: str = "application/json; charset=utf-8"


class FakeAmoCRMServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the amoCRM API v4 shape."""

    def __init__(self, token: str = TEST_TOKEN) -> None:
        self.token = token
        self.account: dict[str, Any] = dict(ACCOUNT)
        self.leads: list[dict[str, Any]] = [dict(lead) for lead in LEADS]
        self.pipelines: list[dict[str, Any]] = [dict(pipeline) for pipeline in PIPELINES]
        self.contacts: list[dict[str, Any]] = [dict(contact) for contact in CONTACTS]
        self.requests: list[RecordedRequest] = []
        self.overrides: dict[str, Override] = {}
        self._lock = threading.Lock()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._make_handler())
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            kwargs={"poll_interval": 0.02},
            daemon=True,
        )

    @property
    def origin(self) -> str:
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}"

    @property
    def base_url(self) -> str:
        return self.origin

    def start(self) -> FakeAmoCRMServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeAmoCRMServer:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(
        self,
        path: str,
        *,
        status: int,
        body: str,
        content_type: str = "application/json; charset=utf-8",
    ) -> None:
        """Return a raw response for one API-relative path, for example /account or /leads/19619."""
        self.overrides[path] = Override(status, body, content_type)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str, dict[str, str]]:
        return status, json.dumps(payload, ensure_ascii=False), {}

    @classmethod
    def _problem(cls, status: int, detail: str) -> tuple[int, str, dict[str, str]]:
        payload = {
            "title": _TITLES.get(status, "Error"),
            "type": f"https://httpstatus.es/{status}",
            "status": status,
            "detail": detail,
        }
        return cls._json(payload, status)

    def handle(
        self,
        http_method: str,
        raw_path: str,
        headers: dict[str, str],
        body: str,
    ) -> tuple[int, str, dict[str, str]]:
        parts = urlsplit(raw_path)
        path = parts.path
        query = {key: values[-1] for key, values in parse_qs(parts.query, keep_blank_values=True).items()}
        with self._lock:
            self.requests.append(RecordedRequest(http_method, path, query, headers, body))
        if not path.startswith(API_PREFIX + "/"):
            return self._problem(404, "Resource not found")
        relative = path[len(API_PREFIX):].rstrip("/")
        if headers.get("authorization") != f"Bearer {self.token}":
            return self._problem(401, "Invalid access token")
        if http_method != "GET":
            return self._problem(405, "Method not allowed")
        with self._lock:
            override = self.overrides.get(relative)
        if override is not None:
            return override.status, override.body, {"Content-Type": override.content_type}
        if relative == "/account":
            return self._json(dict(self.account))
        if relative == "/leads":
            return self._hal_page(relative, self.leads, query, "leads", ("name",))
        if relative == "/leads/pipelines":
            payload = {
                "_total_items": len(self.pipelines),
                "_links": {"self": {"href": f"{self.origin}{API_PREFIX}/leads/pipelines"}},
                "_embedded": {"pipelines": list(self.pipelines)},
            }
            return self._json(payload)
        if relative.startswith("/leads/"):
            suffix = relative[len("/leads/"):]
            if suffix.isdigit():
                lead = next((item for item in self.leads if item.get("id") == int(suffix)), None)
                if lead is None:
                    return 204, "", {}
                return self._json(lead)
            return self._problem(404, "Resource not found")
        if relative == "/contacts":
            return self._hal_page(relative, self.contacts, query, "contacts", ("name", "first_name", "last_name"))
        return self._problem(404, "Resource not found")

    def _hal_page(
        self,
        relative: str,
        rows: list[dict[str, Any]],
        query: dict[str, str],
        key: str,
        search_fields: tuple[str, ...],
    ) -> tuple[int, str, dict[str, str]]:
        try:
            page = int(query.get("page", "1"))
            limit = int(query.get("limit", "50"))
        except ValueError:
            return self._problem(400, "Invalid page or limit")
        if page < 1 or not 1 <= limit <= 250:
            return self._problem(400, "Invalid page or limit")
        filtered = list(rows)
        search = query.get("query")
        if search:
            needle = search.lower()
            filtered = [
                row
                for row in filtered
                if any(needle in str(row.get(field, "")).lower() for field in search_fields)
            ]
        start = (page - 1) * limit
        chunk = filtered[start:start + limit]
        if not chunk:
            return 204, "", {}
        links: dict[str, Any] = {
            "self": {"href": f"{self.origin}{API_PREFIX}{relative}?page={page}&limit={limit}"},
        }
        if start + limit < len(filtered):
            links["next"] = {"href": f"{self.origin}{API_PREFIX}{relative}?page={page + 1}&limit={limit}"}
        payload = {"_page": page, "_links": links, "_embedded": {key: chunk}}
        return self._json(payload)

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _respond(self, status: int, body: str, headers: dict[str, str]) -> None:
                data = body.encode("utf-8")
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                if status != 204:
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if data:
                    self.wfile.write(data)

            def _collect_headers(self) -> dict[str, str]:
                return {key.lower(): value for key, value in self.headers.items()}

            def _read_body(self) -> str:
                length = int(self.headers.get("Content-Length") or 0)
                return self.rfile.read(length).decode("utf-8") if length else ""

            def do_GET(self) -> None:
                self._respond(*fake.handle("GET", self.path, self._collect_headers(), ""))

            def do_POST(self) -> None:
                self._respond(*fake.handle("POST", self.path, self._collect_headers(), self._read_body()))

            def do_PATCH(self) -> None:
                self._respond(*fake.handle("PATCH", self.path, self._collect_headers(), self._read_body()))

            def do_DELETE(self) -> None:
                self._respond(*fake.handle("DELETE", self.path, self._collect_headers(), ""))

            def log_message(self, format: str, *args: Any) -> None:
                return

        return Handler
