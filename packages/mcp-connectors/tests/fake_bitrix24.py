"""Loopback fake of the Bitrix24 REST API over an inbound webhook used by the offline tests."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

TEST_USER_ID = "1"
TEST_WEBHOOK_SECRET = "SECRET-test_webhook-code-abc"
CREATED_LEAD_ID = 3465
PAGE_SIZE = 50

TIME: dict[str, Any] = {
    "start": 1725292115.0,
    "finish": 1725292115.1,
    "duration": 0.1,
    "processing": 0.05,
    "date_start": "2024-09-02T17:48:35+02:00",
    "date_finish": "2024-09-02T17:48:35+02:00",
    "operating": 0,
}

PROFILE: dict[str, Any] = {
    "ID": "1",
    "ADMIN": True,
    "NAME": "Klaus",
    "LAST_NAME": "Weber",
    "PERSONAL_GENDER": "M",
    "TIME_ZONE": "Europe/Berlin",
    "PERSONAL_PHOTO": "https://portal.example/upload/main/photo.jpg",
}

DEALS: list[dict[str, Any]] = [
    {
        "ID": "410",
        "TITLE": "New Deal #1",
        "TYPE_ID": "COMPLEX",
        "STAGE_ID": "C1:NEW",
        "CATEGORY_ID": "1",
        "OPPORTUNITY": "1000000.00",
        "CURRENCY_ID": "RUB",
        "PROBABILITY": "99",
        "COMPANY_ID": "9",
        "CONTACT_ID": "84",
        "ASSIGNED_BY_ID": "1",
        "SOURCE_ID": "CALLBACK",
        "OPENED": "Y",
        "CLOSED": "N",
        "DATE_CREATE": "2024-08-30T14:29:00+02:00",
        "DATE_MODIFY": "2024-08-30T14:29:00+02:00",
        "COMMENTS": "[B]Example comment[/B]",
    },
    {
        "ID": "411",
        "TITLE": "Second Deal",
        "TYPE_ID": "GOODS",
        "STAGE_ID": "C1:PREPARATION",
        "CATEGORY_ID": "1",
        "OPPORTUNITY": "25000.50",
        "CURRENCY_ID": "RUB",
        "ASSIGNED_BY_ID": "1",
        "CLOSED": "N",
        "DATE_CREATE": "2024-08-31T10:00:00+02:00",
    },
    {
        "ID": "412",
        "TITLE": "Third Deal",
        "TYPE_ID": "SERVICES",
        "STAGE_ID": "NEW",
        "CATEGORY_ID": "0",
        "OPPORTUNITY": "5000",
        "CURRENCY_ID": "RUB",
        "ASSIGNED_BY_ID": "2",
        "CLOSED": "Y",
        "DATE_CREATE": "2024-09-01T12:00:00+02:00",
    },
]

TASKS: list[dict[str, Any]] = [
    {
        "id": "8017",
        "title": "Prepare report",
        "status": "2",
        "deadline": "2025-10-24T19:00:00+02:00",
        "createdDate": "2025-06-04T16:15:55+02:00",
        "responsibleId": "547",
        "priority": "2",
        "description": "Long task description that the compact view must omit",
    },
    {
        "id": "8018",
        "title": "Call client",
        "status": "3",
        "deadline": None,
        "createdDate": "2025-06-05T09:00:00+02:00",
        "responsibleId": "13",
        "priority": "1",
    },
    {
        "id": "8019",
        "title": "Closed task",
        "status": "5",
        "deadline": "2025-06-10T18:00:00+02:00",
        "createdDate": "2025-06-01T08:00:00+02:00",
        "responsibleId": "547",
        "priority": "0",
    },
]


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    body: Any
    headers: dict[str, str]


class FakeBitrix24Server:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the Bitrix24 webhook REST shape."""

    def __init__(self, user_id: str = TEST_USER_ID, secret: str = TEST_WEBHOOK_SECRET) -> None:
        self.user_id = user_id
        self.secret = secret
        self.profile: dict[str, Any] = dict(PROFILE)
        self.deals: list[dict[str, Any]] = [dict(deal) for deal in DEALS]
        self.tasks: list[dict[str, Any]] = [dict(task) for task in TASKS]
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
        return f"http://{host}:{port}"

    @property
    def prefix(self) -> str:
        return f"/rest/{self.user_id}/{self.secret}/"

    @property
    def webhook_url(self) -> str:
        return f"{self.base_url}{self.prefix}"

    def start(self) -> FakeBitrix24Server:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeBitrix24Server:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(self, method: str, *, status: int, body: str) -> None:
        """Return a raw body for one REST method instead of the canned response."""
        self.overrides[method] = (status, body)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str]:
        return status, json.dumps(payload, ensure_ascii=False)

    @staticmethod
    def _error(description: str, *, status: int = 400, code: str = "") -> tuple[int, str]:
        return status, json.dumps({"error": code, "error_description": description}, ensure_ascii=False)

    def _ok(self, result: Any, **extra: Any) -> tuple[int, str]:
        payload: dict[str, Any] = {"result": result, "time": TIME}
        payload.update(extra)
        return self._json(payload)

    def handle(self, http_method: str, raw_path: str, raw_body: bytes, headers: dict[str, str]) -> tuple[int, str]:
        try:
            body: Any = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            body = None
        with self._lock:
            self.requests.append(RecordedRequest(http_method, raw_path, body, headers))
        if not raw_path.startswith(self.prefix):
            return self._error(f"Method not found: {raw_path}", status=404, code="ERROR_METHOD_NOT_FOUND")
        remainder = raw_path[len(self.prefix):]
        if not remainder.endswith(".json"):
            return self._error("Method not found!", status=404, code="ERROR_METHOD_NOT_FOUND")
        method = remainder[: -len(".json")]
        if http_method != "POST":
            return self._error("Expected a POST request with a JSON body")
        if not isinstance(body, dict):
            return self._error("Request body must be a JSON object")
        with self._lock:
            override = self.overrides.get(method)
        if override is not None:
            return override
        if method == "profile":
            return self._profile()
        if method == "crm.deal.list":
            return self._list_deals(body)
        if method == "crm.deal.get":
            return self._get_deal(body)
        if method == "tasks.task.list":
            return self._list_tasks(body)
        if method == "crm.lead.add":
            return self._add_lead(body)
        return self._error("Method not found!", status=404, code="ERROR_METHOD_NOT_FOUND")

    def _profile(self) -> tuple[int, str]:
        return self._ok(dict(self.profile))

    def _list_deals(self, body: dict[str, Any]) -> tuple[int, str]:
        filter_value = body.get("filter")
        if filter_value is not None and not isinstance(filter_value, dict):
            return self._error("Parameter 'filter' must be array.")
        start = body.get("start", 0)
        if not isinstance(start, int) or isinstance(start, bool) or start < 0:
            return self._error("Parameter 'start' must be a non-negative integer.")
        deals = list(self.deals)
        if isinstance(filter_value, dict) and "STAGE_ID" in filter_value:
            deals = [deal for deal in deals if deal.get("STAGE_ID") == filter_value["STAGE_ID"]]
        page = deals[start : start + PAGE_SIZE]
        extra: dict[str, Any] = {"total": len(deals)}
        if start + PAGE_SIZE < len(deals):
            extra["next"] = start + PAGE_SIZE
        return self._ok(page, **extra)

    def _get_deal(self, body: dict[str, Any]) -> tuple[int, str]:
        deal_id = body.get("id", body.get("ID"))
        if isinstance(deal_id, bool) or not isinstance(deal_id, int) or deal_id < 1:
            return self._error("ID is not defined or invalid")
        deal = next((item for item in self.deals if item["ID"] == str(deal_id)), None)
        if deal is None:
            return self._error("Not found")
        return self._ok(dict(deal))

    def _list_tasks(self, body: dict[str, Any]) -> tuple[int, str]:
        filter_value = body.get("filter")
        if filter_value is not None and not isinstance(filter_value, dict):
            return self._error("Parameter 'filter' must be array.")
        start = body.get("start", 0)
        if not isinstance(start, int) or isinstance(start, bool) or start < 0:
            return self._error("Parameter 'start' must be a non-negative integer.")
        order = body.get("order")
        tasks = list(self.tasks)
        if isinstance(order, dict) and str(order.get("ID", "")).lower() == "desc":
            tasks = sorted(tasks, key=lambda task: int(task["id"]), reverse=True)
        if isinstance(filter_value, dict) and "REAL_STATUS" in filter_value:
            tasks = [task for task in tasks if task["status"] == str(filter_value["REAL_STATUS"])]
        page = tasks[start : start + PAGE_SIZE]
        extra: dict[str, Any] = {"total": len(tasks)}
        if start + PAGE_SIZE < len(tasks):
            extra["next"] = start + PAGE_SIZE
        return self._ok({"tasks": page}, **extra)

    def _add_lead(self, body: dict[str, Any]) -> tuple[int, str]:
        fields = body.get("fields")
        if not isinstance(fields, dict):
            return self._error("Parameter 'fields' must be array.")
        title = fields.get("TITLE")
        if not isinstance(title, str) or not title.strip():
            return self._error("Lead title is not specified")
        phone = fields.get("PHONE")
        if phone is not None and (
            not isinstance(phone, list)
            or not all(isinstance(item, dict) and isinstance(item.get("VALUE"), str) and item["VALUE"] for item in phone)
        ):
            return self._error("Invalid phone value")
        return self._ok(CREATED_LEAD_ID)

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

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                status, body = fake.handle("POST", self.path, raw, self._collect_headers())
                self._respond(status, body)

            def do_GET(self) -> None:
                status, body = fake.handle("GET", self.path, b"", self._collect_headers())
                self._respond(status, body)

            def log_message(self, format: str, *args: Any) -> None:
                return

        return Handler
