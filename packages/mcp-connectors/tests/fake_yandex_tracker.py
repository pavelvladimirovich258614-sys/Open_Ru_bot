"""Loopback fake of the Yandex Tracker API v3 used by the offline tests."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

TEST_TOKEN = "test-yandex-tracker-oauth-token-a1b2c3d4"
TEST_ORG_ID = "1234567"
API_PREFIX = "/v3"
CREATED_AT = "2026-12-20T09:00:00.000+0000"

MYSELF: dict[str, Any] = {
    "self": "https://api.tracker.yandex.net/v3/users/1200001",
    "uid": 1200001,
    "login": "username",
    "trackerUid": 1200001,
    "passportUid": 1200001,
    "cloudUid": "bfbdrb1aa2480001",
    "firstName": "Иван",
    "lastName": "Петров",
    "display": "Иван Петров",
    "email": "ivan@example.invalid",
    "organizationInfo": {
        "name": "Ромашка",
        "domain": "example.invalid",
        "directoryId": "1234567",
    },
    "external": False,
    "admin": False,
    "hasLicense": True,
    "dismissed": False,
}

QUEUES: list[dict[str, Any]] = [
    {
        "self": "https://api.tracker.yandex.net/v3/queues/TEST",
        "id": "3",
        "key": "TEST",
        "version": 5,
        "name": "Test",
        "description": "Тестовая очередь",
        "lead": {"id": "11", "display": "Иван Петров"},
        "assignAuto": False,
    },
    {
        "self": "https://api.tracker.yandex.net/v3/queues/DEV",
        "id": "4",
        "key": "DEV",
        "version": 2,
        "name": "Разработка",
        "description": "Очередь разработки",
        "lead": {"id": "12", "display": "Мария Сидорова"},
    },
]

ISSUES: list[dict[str, Any]] = [
    {
        "self": "https://api.tracker.yandex.net/v3/issues/TEST-1",
        "id": "600000000000000000000001",
        "key": "TEST-1",
        "version": 3,
        "summary": "Настроить выгрузку отчёта",
        "description": "Собрать данные из CRM и выгрузить в отчёт.",
        "createdAt": "2026-01-10T09:00:00.000+0000",
        "updatedAt": "2026-01-12T10:30:00.000+0000",
        "createdBy": {"id": "11", "display": "Иван Петров"},
        "assignee": {"id": "11", "display": "Иван Петров"},
        "queue": {"id": "3", "key": "TEST", "display": "Test"},
        "status": {"id": "1", "key": "open", "display": "Открыт"},
        "type": {"id": "1", "key": "task", "display": "Задача"},
        "priority": {"id": "2", "key": "normal", "display": "Средний"},
        "tags": ["отчёт"],
        "favorite": False,
    },
    {
        "self": "https://api.tracker.yandex.net/v3/issues/TEST-2",
        "id": "600000000000000000000002",
        "key": "TEST-2",
        "version": 1,
        "summary": "Починить интеграцию с CRM",
        "description": "После обновления API перестала работать синхронизация.",
        "createdAt": "2026-01-11T11:00:00.000+0000",
        "updatedAt": "2026-01-13T12:00:00.000+0000",
        "queue": {"id": "3", "key": "TEST", "display": "Test"},
        "status": {"id": "2", "key": "inProgress", "display": "В работе"},
        "type": {"id": "2", "key": "bug", "display": "Ошибка"},
        "priority": {"id": "3", "key": "high", "display": "Высокий"},
        "favorite": False,
    },
    {
        "self": "https://api.tracker.yandex.net/v3/issues/TEST-3",
        "id": "600000000000000000000003",
        "key": "TEST-3",
        "version": 1,
        "summary": "Обновить документацию",
        "createdAt": "2026-01-12T13:00:00.000+0000",
        "updatedAt": "2026-01-12T13:30:00.000+0000",
        "assignee": {"id": "12", "display": "Мария Сидорова"},
        "queue": {"id": "3", "key": "TEST", "display": "Test"},
        "status": {"id": "1", "key": "open", "display": "Открыт"},
        "type": {"id": "1", "key": "task", "display": "Задача"},
        "priority": {"id": "2", "key": "normal", "display": "Средний"},
        "favorite": False,
    },
    {
        "self": "https://api.tracker.yandex.net/v3/issues/DEV-1",
        "id": "600000000000000000000004",
        "key": "DEV-1",
        "version": 1,
        "summary": "Отрефакторить модуль оплаты",
        "createdAt": "2026-01-14T08:00:00.000+0000",
        "updatedAt": "2026-01-14T09:00:00.000+0000",
        "assignee": {"id": "11", "display": "Иван Петров"},
        "queue": {"id": "4", "key": "DEV", "display": "Разработка"},
        "status": {"id": "1", "key": "open", "display": "Открыт"},
        "type": {"id": "1", "key": "task", "display": "Задача"},
        "priority": {"id": "2", "key": "normal", "display": "Средний"},
        "favorite": False,
    },
]

_TYPE_DISPLAY = {"task": "Задача", "bug": "Ошибка", "story": "История"}


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    body: str
    json_body: Any = None


@dataclass
class Override:
    status: int
    body: str
    content_type: str = "application/json; charset=utf-8"


class FakeYandexTrackerServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the Yandex Tracker API v3 shape."""

    def __init__(
        self,
        token: str = TEST_TOKEN,
        org_id: str = TEST_ORG_ID,
        *,
        org_header: str = "X-Org-ID",
        auth_scheme: str = "OAuth",
    ) -> None:
        self.token = token
        self.org_id = org_id
        self.org_header = org_header
        self.auth_scheme = auth_scheme
        self.myself: dict[str, Any] = dict(MYSELF)
        self.queues: list[dict[str, Any]] = [dict(queue) for queue in QUEUES]
        self.issues: list[dict[str, Any]] = [dict(issue) for issue in ISSUES]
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
        return f"{self.origin}{API_PREFIX}"

    def start(self) -> FakeYandexTrackerServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeYandexTrackerServer:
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
        """Return a raw response for one API-relative path, for example /myself or /issues/TEST-1."""
        self.overrides[path] = Override(status, body, content_type)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str, dict[str, str]]:
        return status, json.dumps(payload, ensure_ascii=False), {}

    @classmethod
    def _error(cls, status: int, message: str, *, field: str | None = None) -> tuple[int, str, dict[str, str]]:
        errors: Any = {field: message} if field else message
        payload = {"errors": errors, "errorMessages": [message], "statusCode": status}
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
        json_body = None
        if body:
            try:
                json_body = json.loads(body)
            except ValueError:
                json_body = None
        with self._lock:
            self.requests.append(RecordedRequest(http_method, path, query, headers, body, json_body))
        if not path.startswith(API_PREFIX + "/"):
            return self._error(404, "Resource not found")
        relative = path[len(API_PREFIX):].rstrip("/")
        if headers.get("authorization") != f"{self.auth_scheme} {self.token}":
            return self._error(401, "Unauthorized")
        if headers.get(self.org_header.lower()) != self.org_id:
            return self._error(403, "Organization not found", field="org")
        if relative in self.overrides:
            override = self.overrides[relative]
            return override.status, override.body, {"Content-Type": override.content_type}
        if relative == "/myself":
            if http_method != "GET":
                return self._error(405, "Method not allowed")
            return self._json(dict(self.myself))
        if relative == "/issues/_search":
            if http_method != "POST":
                return self._error(405, "Method not allowed")
            return self._search(query, json_body)
        if relative == "/issues":
            if http_method == "POST":
                return self._create_issue(json_body)
            if http_method == "GET":
                return self._error(404, "Resource not found")
            return self._error(405, "Method not allowed")
        if relative.startswith("/issues/"):
            if http_method != "GET":
                return self._error(405, "Method not allowed")
            key = relative[len("/issues/"):]
            issue = next((item for item in self.issues if item.get("key") == key), None)
            if issue is None:
                return self._error(404, "Issue not found", field="issue")
            return self._json(issue)
        if relative == "/queues":
            if http_method != "GET":
                return self._error(405, "Method not allowed")
            return self._page(self.queues, query)
        return self._error(404, "Resource not found")

    def _page(self, rows: list[dict[str, Any]], query: dict[str, str]) -> tuple[int, str, dict[str, str]]:
        try:
            per_page = int(query.get("perPage", "50"))
            page = int(query.get("page", "1"))
        except ValueError:
            return self._error(400, "Invalid perPage or page")
        if per_page < 1 or page < 1:
            return self._error(400, "Invalid perPage or page")
        start = (page - 1) * per_page
        chunk = rows[start:start + per_page]
        total = len(rows)
        pages = (total + per_page - 1) // per_page
        headers = {"X-Total-Count": str(total), "X-Total-Pages": str(pages)}
        return 200, json.dumps(chunk, ensure_ascii=False), headers

    def _search(self, query: dict[str, str], body: Any) -> tuple[int, str, dict[str, str]]:
        if not isinstance(body, dict):
            return self._error(400, "Request body must be a JSON object", field="body")
        if "query" in body:
            needle = str(body["query"]).lower()
            matched = [
                issue
                for issue in self.issues
                if needle in str(issue.get("summary", "")).lower()
                or needle in str(issue.get("key", "")).lower()
            ]
        elif "queue" in body:
            queue_key = str(body["queue"]).upper()
            matched = [
                issue
                for issue in self.issues
                if str(issue.get("queue", {}).get("key", "")).upper() == queue_key
            ]
        elif "filter" in body:
            filters = body["filter"]
            if not isinstance(filters, dict):
                return self._error(400, "Filter must be a JSON object", field="filter")
            matched = [issue for issue in self.issues if self._matches(issue, filters)]
        else:
            return self._error(400, "Specify filter or query", field="filter")
        return self._page(matched, query)

    @staticmethod
    def _matches(issue: dict[str, Any], filters: dict[str, Any]) -> bool:
        for field, value in filters.items():
            text = str(value)
            if field == "queue":
                if str(issue.get("queue", {}).get("key", "")).upper() != text.upper():
                    return False
            elif field == "status":
                status = issue.get("status") or {}
                if text.lower() not in {str(status.get("key", "")).lower(), str(status.get("display", "")).lower()}:
                    return False
            elif field == "assignee":
                assignee = issue.get("assignee")
                if text == "empty()":
                    if assignee is not None:
                        return False
                elif not isinstance(assignee, dict) or text.lower() not in {
                    str(assignee.get("id", "")).lower(),
                    str(assignee.get("display", "")).lower(),
                }:
                    return False
            else:
                return False
        return True

    def _create_issue(self, body: Any) -> tuple[int, str, dict[str, str]]:
        if not isinstance(body, dict):
            return self._error(400, "Request body must be a JSON object", field="body")
        summary = body.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            return self._error(400, "Field is required", field="summary")
        raw_queue = body.get("queue")
        if isinstance(raw_queue, dict):
            queue_ref = raw_queue.get("key") or raw_queue.get("id")
        else:
            queue_ref = raw_queue
        if queue_ref is None or str(queue_ref).strip() == "":
            return self._error(400, "Field is required", field="queue")
        queue = next(
            (
                item
                for item in self.queues
                if str(item.get("key", "")).upper() == str(queue_ref).upper()
                or str(item.get("id", "")) == str(queue_ref)
            ),
            None,
        )
        if queue is None:
            return self._error(404, "Queue not found", field="queue")
        queue_key = queue["key"]
        numbers = []
        prefix = f"{queue_key}-"
        for issue in self.issues:
            key = str(issue.get("key", ""))
            if key.startswith(prefix) and key[len(prefix):].isdigit():
                numbers.append(int(key[len(prefix):]))
        number = max(numbers, default=0) + 1
        raw_type = body.get("type")
        if isinstance(raw_type, dict):
            type_key = str(raw_type.get("key") or raw_type.get("id") or "task")
            type_ref = {"id": str(raw_type.get("id") or "1"), "key": type_key, "display": str(raw_type.get("display") or _TYPE_DISPLAY.get(type_key, type_key))}
        elif isinstance(raw_type, str) and raw_type.strip():
            type_key = raw_type.strip()
            type_ref = {"id": "2" if type_key == "bug" else "1", "key": type_key, "display": _TYPE_DISPLAY.get(type_key, type_key)}
        else:
            type_ref = {"id": "1", "key": "task", "display": "Задача"}
        issue: dict[str, Any] = {
            "self": f"https://api.tracker.yandex.net/v3/issues/{queue_key}-{number}",
            "id": f"60000000000000000000{len(self.issues) + 1:04d}",
            "key": f"{queue_key}-{number}",
            "version": 1,
            "summary": summary.strip(),
            "createdAt": CREATED_AT,
            "updatedAt": CREATED_AT,
            "createdBy": {"id": "11", "display": "Иван Петров"},
            "queue": {"id": str(queue["id"]), "key": queue_key, "display": str(queue["name"])},
            "status": {"id": "1", "key": "open", "display": "Открыт"},
            "type": type_ref,
            "priority": {"id": "2", "key": "normal", "display": "Средний"},
            "favorite": False,
        }
        description = body.get("description")
        if isinstance(description, str) and description.strip():
            issue["description"] = description.strip()
        self.issues.append(issue)
        return self._json(issue, 201)

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _respond(self, status: int, body: str, headers: dict[str, str]) -> None:
                data = body.encode("utf-8")
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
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
