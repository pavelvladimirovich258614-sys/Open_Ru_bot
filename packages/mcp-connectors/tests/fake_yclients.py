"""Loopback fake of the YClients REST API v1 used by the offline tests."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

TEST_PARTNER_TOKEN = "test-yclients-partner-token-a1b2c3d4e5f6"
TEST_USER_TOKEN = "test-yclients-user-token-0f9e8d7c6b5a"
API_PREFIX = "/api/v1"
ACCEPT = "application/vnd.yclients.v2+json"

COMPANY_ID = 37532
OTHER_COMPANY_ID = 1051
STAFF_ID = 1001539
OTHER_STAFF_ID = 1001540
CATEGORY_ID = 83167
OTHER_CATEGORY_ID = 83168

COMPANIES: list[dict[str, Any]] = [
    {
        "id": "37532",
        "title": "Салон Аврора",
        "short_descr": "Салон красоты",
        "active": "1",
        "phone": "+7 495 000-00-01",
        "country": "Россия",
        "city_id": 1,
        "city": "Москва",
        "timezone_name": "Europe/Moscow",
        "address": "Большой Саввинский пер., д. 3",
        "active_staff_count": 2,
        "next_slot": "2026-01-20T10:10:00+0300",
    },
    {
        "id": "1051",
        "title": "Салон Аврора 2",
        "short_descr": "",
        "active": "1",
        "phone": "+7 812 000-00-02",
        "country": "Россия",
        "city_id": 2,
        "city": "Санкт-Петербург",
        "timezone_name": "Europe/Moscow",
        "address": "Невский пр., д. 1",
        "active_staff_count": 3,
    },
]

COMPANY_DETAIL: dict[str, Any] = {
    "id": COMPANY_ID,
    "title": "Салон Аврора",
    "short_descr": "Салон красоты",
    "country": "Россия",
    "city": "Москва",
    "timezone_name": "Europe/Moscow",
    "address": "Большой Саввинский пер., д. 3",
    "zip": 119435,
    "phone": "+7 495 000-00-01",
    "site": "aurora.example",
    "active": 1,
    "active_staff_count": 2,
    "next_slot": "2026-01-20T10:10:00+0300",
    "description": "Самая <strong>лучшая</strong> студия",
}

STAFF: list[dict[str, Any]] = [
    {
        "id": STAFF_ID,
        "name": "Анна Смирнова",
        "company_id": COMPANY_ID,
        "specialization": "парикмахер",
        "position": {"id": 1, "title": "Мастер"},
        "fired": 0,
        "hidden": 0,
        "status": 0,
        "is_online": True,
        "is_bookable": True,
        "email": "anna@aurora.example",
        "phone": "+7 916 000-00-01",
    },
    {
        "id": OTHER_STAFF_ID,
        "name": "Иван Петров",
        "company_id": COMPANY_ID,
        "specialization": "барбер",
        "position": {"id": 2, "title": "Барбер"},
        "fired": 0,
        "hidden": 0,
        "status": 0,
        "is_online": False,
        "is_bookable": True,
    },
]

SERVICES: list[dict[str, Any]] = [
    {
        "id": "83169",
        "title": "Мужская стрижка",
        "category_id": str(CATEGORY_ID),
        "price_min": "1300.00",
        "price_max": "1500.00",
        "discount": "0",
        "comment": "",
        "active": "1",
        "duration": 3600,
        "is_multi": False,
        "staff": [{"id": str(STAFF_ID), "seance_length": "3600"}],
    },
    {
        "id": "83170",
        "title": "Окрашивание",
        "category_id": str(OTHER_CATEGORY_ID),
        "price_min": "4500.00",
        "price_max": "7000.00",
        "discount": "0",
        "comment": "Цена зависит от длины волос",
        "active": "1",
        "duration": 7200,
        "is_multi": False,
        "staff": [{"id": str(OTHER_STAFF_ID), "seance_length": "7200"}],
    },
]

RECORDS: list[dict[str, Any]] = [
    {
        "id": 2,
        "company_id": COMPANY_ID,
        "staff_id": STAFF_ID,
        "services": [
            {
                "id": 83169,
                "title": "Мужская стрижка",
                "cost": 1300,
                "cost_to_pay": 1300,
                "discount": 0,
                "amount": 1,
            }
        ],
        "staff": {"id": STAFF_ID, "name": "Анна Смирнова", "specialization": "парикмахер"},
        "client": {"id": 572, "name": "Олег Иванов", "phone": "+79160000002", "email": "oleg@example.invalid"},
        "date": "2026-01-20 10:00:00",
        "datetime": "2026-01-20T10:00:00+03:00",
        "comment": "первый визит",
        "online": False,
        "attendance": 0,
        "confirmed": 1,
        "seance_length": 3600,
        "paid_full": 0,
        "deleted": False,
    },
    {
        "id": 9,
        "company_id": COMPANY_ID,
        "staff_id": OTHER_STAFF_ID,
        "services": [],
        "staff": {"id": OTHER_STAFF_ID, "name": "Иван Петров", "specialization": "барбер"},
        "client": None,
        "date": "2026-01-21 12:00:00",
        "datetime": "2026-01-21T12:00:00+03:00",
        "comment": "",
        "online": True,
        "attendance": 1,
        "confirmed": 1,
        "seance_length": 1800,
        "paid_full": 1,
        "deleted": False,
    },
    {
        "id": 10,
        "company_id": COMPANY_ID,
        "staff_id": STAFF_ID,
        "services": [],
        "staff": {"id": STAFF_ID, "name": "Анна Смирнова"},
        "client": None,
        "date": "2026-01-25 15:00:00",
        "datetime": "2026-01-25T15:00:00+03:00",
        "online": False,
        "attendance": 0,
        "confirmed": 0,
        "seance_length": 3600,
        "paid_full": 0,
        "deleted": False,
    },
]


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]


class FakeYClientsServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the YClients REST API v1 shape."""

    def __init__(self, partner_token: str = TEST_PARTNER_TOKEN, user_token: str | None = TEST_USER_TOKEN) -> None:
        self.partner_token = partner_token
        self.user_token = user_token
        self.companies: list[dict[str, Any]] = [dict(company) for company in COMPANIES]
        self.company_detail: dict[str, Any] = dict(COMPANY_DETAIL)
        self.staff: list[dict[str, Any]] = [dict(member) for member in STAFF]
        self.services: list[dict[str, Any]] = [dict(service) for service in SERVICES]
        self.records: list[dict[str, Any]] = [dict(record) for record in RECORDS]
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

    @property
    def authorization(self) -> str:
        if self.user_token:
            return f"Bearer {self.partner_token}, User {self.user_token}"
        return f"Bearer {self.partner_token}"

    def start(self) -> FakeYClientsServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeYClientsServer:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(self, path: str, *, status: int, body: str) -> None:
        """Return a raw body for one API-relative path, for example /companies or /company/37532."""
        self.overrides[path.rstrip("/")] = (status, body)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str]:
        return status, json.dumps(payload, ensure_ascii=False)

    @classmethod
    def _error(cls, status: int, message: str) -> tuple[int, str]:
        return cls._json({"success": False, "data": None, "meta": {"message": message}}, status)

    def handle(self, http_method: str, raw_path: str, headers: dict[str, str]) -> tuple[int, str]:
        parts = urlsplit(raw_path)
        path = parts.path
        query = {key: values[-1] for key, values in parse_qs(parts.query, keep_blank_values=True).items()}
        with self._lock:
            self.requests.append(RecordedRequest(http_method, path, query, headers))
        if not path.startswith(API_PREFIX + "/"):
            return self._error(404, "Ресурс не найден")
        if headers.get("authorization") != self.authorization:
            return self._error(401, "Необходим токен авторизации")
        if headers.get("accept") != ACCEPT:
            return self._error(400, f"Заголовок Accept должен быть равен {ACCEPT}")
        if http_method != "GET":
            return self._error(405, "Метод не поддерживается")
        relative = path[len(API_PREFIX):].rstrip("/")
        with self._lock:
            override = self.overrides.get(relative)
        if override is not None:
            return override
        if relative == "/companies":
            return self._companies(query)
        if relative.startswith("/company/"):
            return self._company(relative, query)
        if relative.startswith("/records/"):
            company = relative[len("/records/"):]
            if company.isdigit():
                if int(company) != COMPANY_ID:
                    return self._error(404, "Компания не найдена")
                return self._records(query)
        return self._error(404, "Ресурс не найден")

    def _company(self, relative: str, query: dict[str, str]) -> tuple[int, str]:
        parts = relative.split("/")
        if len(parts) not in (3, 4) or not parts[2].isdigit():
            return self._error(404, "Ресурс не найден")
        if parts[2] != str(COMPANY_ID):
            return self._error(404, "Компания не найдена")
        if len(parts) == 3:
            return self._json({"success": True, "data": dict(self.company_detail), "meta": {}})
        if parts[3] == "staff":
            return self._json(
                {
                    "success": True,
                    "data": [dict(member) for member in self.staff],
                    "meta": {"total_count": len(self.staff)},
                }
            )
        if parts[3] == "services":
            rows = [dict(service) for service in self.services]
            category = query.get("category_id")
            if category is not None:
                rows = [row for row in rows if str(row.get("category_id")) == category]
            staff_id = query.get("staff_id")
            if staff_id is not None:
                rows = [
                    row
                    for row in rows
                    if any(str(member.get("id")) == staff_id for member in row.get("staff", []))
                ]
            return self._json({"success": True, "data": rows, "meta": {"total_count": len(rows)}})
        return self._error(404, "Ресурс не найден")

    def _paging(self, query: dict[str, str]) -> tuple[int, int] | tuple[None, None]:
        try:
            page = int(query.get("page", "1"))
            count = int(query.get("count", "20"))
        except ValueError:
            return None, None
        if page < 1 or count < 1:
            return None, None
        return page, count

    def _companies(self, query: dict[str, str]) -> tuple[int, str]:
        rows = [dict(company) for company in self.companies]
        city_id = query.get("city_id")
        if city_id is not None:
            rows = [row for row in rows if str(row.get("city_id")) == city_id]
        page, count = self._paging(query)
        if page is None or count is None:
            return self._error(400, "Недопустимое значение фильтра")
        page_rows = rows[(page - 1) * count : page * count]
        return self._json({"success": True, "data": page_rows, "meta": {}})

    def _records(self, query: dict[str, str]) -> tuple[int, str]:
        rows = [dict(record) for record in self.records]
        staff_id = query.get("staff_id")
        if staff_id is not None:
            rows = [row for row in rows if str(row.get("staff_id")) == staff_id]
        start_date = query.get("start_date")
        if start_date:
            rows = [row for row in rows if str(row.get("date", ""))[:10] >= start_date]
        end_date = query.get("end_date")
        if end_date:
            rows = [row for row in rows if str(row.get("date", ""))[:10] <= end_date]
        page, count = self._paging(query)
        if page is None or count is None:
            return self._error(400, "Недопустимое значение фильтра")
        page_rows = rows[(page - 1) * count : page * count]
        return self._json(
            {"success": True, "data": page_rows, "meta": {"page": page, "total_count": len(rows)}}
        )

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
