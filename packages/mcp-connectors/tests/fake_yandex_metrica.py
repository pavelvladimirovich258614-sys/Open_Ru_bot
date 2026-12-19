"""Loopback fake of the Yandex Metrica API used by the offline tests."""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

TEST_TOKEN = "yandex-metrica-test-oauth-token-b2c3d4e5f6"
COUNTER_ID = 44147844
SECOND_COUNTER_ID = 2215573
COUNTER_PATH = re.compile(r"^/management/v1/counter/(\d+)$")
GOALS_PATH = re.compile(r"^/management/v1/counter/(\d+)/goals$")

COUNTERS: list[dict[str, Any]] = [
    {
        "id": COUNTER_ID,
        "name": "Сайт агентства",
        "site2": {"site": "agency.example"},
        "status": "Active",
        "type": "simple",
        "permission": "own",
        "owner_login": "test-user",
        "time_zone_name": "Europe/Moscow",
        "create_time": "2024-01-15T10:00:00Z",
        "favorite": 0,
        "activity_status": "low",
    },
    {
        "id": SECOND_COUNTER_ID,
        "name": "Интернет-магазин",
        "site": "shop.example",
        "status": "Active",
        "type": "simple",
        "permission": "view",
        "owner_login": "test-user",
        "time_zone_name": "Asia/Yekaterinburg",
        "create_time": "2024-06-01T08:30:00Z",
        "favorite": 1,
        "activity_status": "high",
    },
]

GOALS: dict[int, list[dict[str, Any]]] = {
    COUNTER_ID: [
        {
            "id": 1001,
            "name": "Заявка отправлена",
            "type": "action",
            "status": "Active",
            "goal_source": "user",
            "is_favorite": 1,
            "default_price": 500.0,
            "conditions": [{"type": "contain", "url": "/thanks"}],
        },
        {
            "id": 1002,
            "name": "Посещение страницы контактов",
            "type": "url",
            "status": "Active",
            "goal_source": "user",
            "is_favorite": 0,
            "conditions": [{"type": "contain", "url": "/contacts"}],
        },
        {
            "id": 1003,
            "name": "Звонок",
            "type": "visit_duration",
            "status": "Archived",
            "goal_source": "auto",
            "is_favorite": 0,
        },
    ],
    SECOND_COUNTER_ID: [],
}


def _site_of(counter: dict[str, Any]) -> str:
    site = counter.get("site")
    if isinstance(site, str) and site:
        return site
    site2 = counter.get("site2")
    if isinstance(site2, dict) and isinstance(site2.get("site"), str):
        return site2["site"]
    return ""


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    raw_query: str
    query: dict[str, str]
    headers: dict[str, str]


class FakeYandexMetricaServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the Yandex Metrica API shape."""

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
        return f"http://{host}:{port}"

    def start(self) -> FakeYandexMetricaServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeYandexMetricaServer:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(self, path: str, *, status: int, body: str) -> None:
        """Return a raw body for one API path, for example /stat/v1/data or /management/v1/counters."""
        self.overrides[path] = (status, body)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str]:
        return status, json.dumps(payload, ensure_ascii=False)

    @staticmethod
    def _error(status: int, error_type: str, message: str) -> tuple[int, str]:
        payload = {
            "errors": [{"error_type": error_type, "message": message}],
            "code": status,
            "message": message,
        }
        return status, json.dumps(payload, ensure_ascii=False)

    def handle(self, http_method: str, raw_path: str, headers: dict[str, str]) -> tuple[int, str]:
        parts = urlsplit(raw_path)
        path = parts.path
        raw_query = parts.query
        query = {key: values[-1] for key, values in parse_qs(raw_query, keep_blank_values=True).items()}
        with self._lock:
            self.requests.append(RecordedRequest(http_method, path, raw_query, query, headers))
        if headers.get("authorization") != f"OAuth {self.token}":
            return self._error(401, "unauthorized", "Неавторизованный пользователь")
        if http_method != "GET":
            return self._error(405, "not_acceptable", "Method not allowed")
        with self._lock:
            override = self.overrides.get(path)
        if override is not None:
            return override
        if path == "/management/v1/counters":
            return self._counters(query)
        if path == "/stat/v1/data":
            return self._stats(query)
        counter_match = COUNTER_PATH.match(path)
        if counter_match:
            return self._counter(int(counter_match.group(1)))
        goals_match = GOALS_PATH.match(path)
        if goals_match:
            return self._goals(int(goals_match.group(1)))
        return self._error(404, "not_found", "Указанный объект не найден")

    def _counters(self, query: dict[str, str]) -> tuple[int, str]:
        try:
            per_page = int(query.get("per_page", "1000"))
        except ValueError:
            return self._error(400, "invalid_parameter", "Неверно задан параметр per_page")
        if not 1 <= per_page <= 10000:
            return self._error(400, "invalid_parameter", "Неверно задан параметр per_page")
        counters = [dict(counter) for counter in COUNTERS]
        search = query.get("search_string")
        if search:
            needle = search.lower()
            counters = [
                counter
                for counter in counters
                if needle in str(counter.get("name", "")).lower()
                or needle in _site_of(counter).lower()
                or needle in str(counter.get("id", ""))
            ]
        return self._json({"rows": len(counters), "counters": counters[:per_page]})

    def _counter(self, counter_id: int) -> tuple[int, str]:
        for counter in COUNTERS:
            if counter["id"] == counter_id:
                return self._json({"counter": dict(counter)})
        return self._error(404, "not_found", "Счетчик не найден")

    def _goals(self, counter_id: int) -> tuple[int, str]:
        if not any(counter["id"] == counter_id for counter in COUNTERS):
            return self._error(404, "not_found", "Счетчик не найден")
        return self._json({"goals": [dict(goal) for goal in GOALS.get(counter_id, [])]})

    def _stats(self, query: dict[str, str]) -> tuple[int, str]:
        ids = query.get("ids")
        if not ids:
            return self._error(400, "missing_parameter", "Не указан обязательный параметр ids")
        metrics = [item for item in query.get("metrics", "").split(",") if item]
        if not metrics:
            return self._error(400, "missing_parameter", "Не указан обязательный параметр metrics")
        if len(metrics) > 20:
            return self._error(400, "invalid_parameter", "Превышен лимит количества метрик")
        dimensions = [item for item in query.get("dimensions", "").split(",") if item]
        if len(dimensions) > 10:
            return self._error(400, "invalid_parameter", "Превышен лимит количества группировок")
        try:
            limit = int(query.get("limit", "100"))
        except ValueError:
            return self._error(400, "invalid_parameter", "Неверно задан параметр limit")
        if limit < 1:
            return self._error(400, "invalid_parameter", "Неверно задан параметр limit")
        if dimensions:
            rows = [
                {
                    "dimensions": [
                        {
                            "name": "Переходы из поисковых систем",
                            "id": "organic",
                            "favicon": "https://favicon.yandex.net/favicon/v2/example",
                        },
                        *[{"name": f"group-{j + 1}", "id": f"g{j + 1}"} for j in range(len(dimensions) - 1)],
                    ],
                    "metrics": [800 + i for i in range(len(metrics))],
                },
                {
                    "dimensions": [
                        {"name": "Прямые заходы", "id": "direct"},
                        *[{"name": f"group-{j + 1}", "id": f"g{j + 1}"} for j in range(len(dimensions) - 1)],
                    ],
                    "metrics": [434 + i for i in range(len(metrics))],
                },
            ]
        else:
            rows = [{"dimensions": [], "metrics": [1234 + i for i in range(len(metrics))]}]
        total_rows = len(rows)
        totals = [sum(row["metrics"][i] for row in rows) for i in range(len(metrics))]
        payload = {
            "query": {
                "date1": query.get("date1", "6daysAgo"),
                "date2": query.get("date2", "today"),
                "dimensions": dimensions,
                "metrics": metrics,
                "limit": limit,
                "offset": 1,
                "filters": query.get("filters", ""),
            },
            "data": rows[:limit],
            "total_rows": total_rows,
            "total_rows_rounded": False,
            "sampled": False,
            "sample_share": 1.0,
            "sample_size": total_rows,
            "sample_space": total_rows,
            "contains_sensitive_data": False,
            "data_lag": 3600,
            "totals": totals,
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
