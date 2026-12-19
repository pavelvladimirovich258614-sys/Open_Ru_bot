"""Loopback fake of the YooKassa API v3 used by the offline tests."""

from __future__ import annotations

import base64
import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

TEST_SHOP_ID = "123456"
TEST_SECRET_KEY = "test_yookassa_secret_key_a1b2c3d4e5f6"
API_PREFIX = "/v3"

PAYMENT_SUCCEEDED_ID = "2f9b7b1e-8c3a-4d1e-9f01-111111111111"
PAYMENT_PENDING_ID = "3a8c6c2f-9d4b-4e2f-8a12-222222222222"
PAYMENT_CANCELED_ID = "4b7d5d30-ae5c-4f30-9b23-333333333333"
REFUND_SUCCEEDED_ID = "5c6e4e41-bf6d-4041-8c34-444444444444"
REFUND_PENDING_ID = "6d5f3f52-c07e-4152-9d45-555555555555"

PAYMENT_STATUSES = ("pending", "waiting_for_capture", "succeeded", "canceled")
REFUND_STATUSES = ("pending", "succeeded", "canceled")

PAYMENTS: list[dict[str, Any]] = [
    {
        "id": PAYMENT_SUCCEEDED_ID,
        "status": "succeeded",
        "amount": {"value": "2500.00", "currency": "RUB"},
        "income_amount": {"value": "2425.00", "currency": "RUB"},
        "description": "Оплата заказа № 72",
        "payment_method": {
            "type": "bank_card",
            "id": "pm-1",
            "saved": False,
            "title": "Bank card •••• 4444",
            "card": {
                "first6": "555555",
                "last4": "4444",
                "expiry_year": "2030",
                "expiry_month": "12",
                "card_type": "Mir",
                "issuer_country": "RU",
            },
        },
        "created_at": "2026-01-10T10:00:00.000Z",
        "captured_at": "2026-01-10T10:01:00.000Z",
        "test": True,
        "paid": True,
        "refundable": True,
        "refunded_amount": {"value": "500.00", "currency": "RUB"},
        "receipt_registration": "succeeded",
        "metadata": {"order_id": "ORD-72"},
    },
    {
        "id": PAYMENT_PENDING_ID,
        "status": "pending",
        "amount": {"value": "1200.00", "currency": "RUB"},
        "description": "Оплата заказа № 73",
        "payment_method": {"type": "sbp", "id": "pm-2", "saved": False},
        "created_at": "2026-01-11T11:00:00.000Z",
        "test": True,
        "paid": False,
        "refundable": False,
    },
    {
        "id": PAYMENT_CANCELED_ID,
        "status": "canceled",
        "amount": {"value": "800.00", "currency": "RUB"},
        "payment_method": {
            "type": "bank_card",
            "id": "pm-3",
            "card": {"last4": "0002", "expiry_year": "2029", "expiry_month": "01", "card_type": "Visa"},
        },
        "created_at": "2026-01-09T09:00:00.000Z",
        "test": True,
        "paid": False,
        "cancellation_details": {"party": "payment_network", "reason": "insufficient_funds"},
    },
]

REFUNDS: list[dict[str, Any]] = [
    {
        "id": REFUND_SUCCEEDED_ID,
        "payment_id": PAYMENT_SUCCEEDED_ID,
        "status": "succeeded",
        "amount": {"value": "500.00", "currency": "RUB"},
        "description": "Частичный возврат",
        "created_at": "2026-01-12T12:00:00.000Z",
        "receipt_registration": "succeeded",
        "metadata": {"order_id": "ORD-72"},
    },
    {
        "id": REFUND_PENDING_ID,
        "payment_id": PAYMENT_CANCELED_ID,
        "status": "pending",
        "amount": {"value": "800.00", "currency": "RUB"},
        "created_at": "2026-01-13T13:00:00.000Z",
    },
]


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]


class FakeYooKassaServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the YooKassa API v3 shape."""

    def __init__(self, shop_id: str = TEST_SHOP_ID, secret_key: str = TEST_SECRET_KEY) -> None:
        self.shop_id = shop_id
        self.secret_key = secret_key
        self.payments: list[dict[str, Any]] = [dict(payment) for payment in PAYMENTS]
        self.refunds: list[dict[str, Any]] = [dict(refund) for refund in REFUNDS]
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
        encoded = base64.b64encode(f"{self.shop_id}:{self.secret_key}".encode()).decode("ascii")
        return f"Basic {encoded}"

    def start(self) -> FakeYooKassaServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeYooKassaServer:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(self, path: str, *, status: int, body: str) -> None:
        """Return a raw body for one API-relative path, for example /payments or /payments/<id>."""
        self.overrides[path.rstrip("/")] = (status, body)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str]:
        return status, json.dumps(payload, ensure_ascii=False)

    @classmethod
    def _error(cls, status: int, code: str, description: str, *, parameter: str | None = None) -> tuple[int, str]:
        payload: dict[str, Any] = {
            "type": "error",
            "id": f"error-{code}",
            "code": code,
            "description": description,
        }
        if parameter is not None:
            payload["parameter"] = parameter
        return cls._json(payload, status)

    def handle(self, http_method: str, raw_path: str, headers: dict[str, str]) -> tuple[int, str]:
        parts = urlsplit(raw_path)
        path = parts.path
        query = {key: values[-1] for key, values in parse_qs(parts.query, keep_blank_values=True).items()}
        with self._lock:
            self.requests.append(RecordedRequest(http_method, path, query, headers))
        if not path.startswith(API_PREFIX + "/"):
            return self._error(404, "not_found", "Resource not found")
        relative = path[len(API_PREFIX):].rstrip("/")
        if headers.get("authorization") != self.authorization:
            return self._error(401, "invalid_credentials", "Invalid API key provided")
        if http_method != "GET":
            return self._error(405, "invalid_request", "Method not allowed")
        with self._lock:
            override = self.overrides.get(relative)
        if override is not None:
            return override
        if relative == "/payments":
            return self._list(self.payments, query, PAYMENT_STATUSES, ("status",))
        if relative == "/refunds":
            return self._list(self.refunds, query, REFUND_STATUSES, ("status", "payment_id"))
        if relative.startswith("/payments/"):
            return self._single(self.payments, relative[len("/payments/"):], "Payment")
        if relative.startswith("/refunds/"):
            return self._single(self.refunds, relative[len("/refunds/"):], "Refund")
        return self._error(404, "not_found", "Resource not found")

    def _single(self, rows: list[dict[str, Any]], object_id: str, kind: str) -> tuple[int, str]:
        for row in rows:
            if row.get("id") == object_id:
                return self._json(dict(row))
        return self._error(404, "not_found", f"{kind} with id {object_id} not found")

    def _list(
        self,
        rows: list[dict[str, Any]],
        query: dict[str, str],
        statuses: tuple[str, ...],
        filter_fields: tuple[str, ...],
    ) -> tuple[int, str]:
        try:
            limit = int(query.get("limit", "10"))
        except ValueError:
            return self._error(400, "invalid_request", "Invalid limit value", parameter="limit")
        if not 1 <= limit <= 100:
            return self._error(400, "invalid_request", "Limit must be between 1 and 100", parameter="limit")
        status = query.get("status")
        if status is not None and status not in statuses:
            return self._error(400, "invalid_request", f"Invalid status value: {status}", parameter="status")
        filtered = [row for row in rows if self._matches(row, query, filter_fields)]
        cursor = query.get("cursor")
        start = 0
        if cursor:
            ids = [row.get("id") for row in filtered]
            if cursor not in ids:
                return self._error(400, "invalid_request", "Invalid cursor value", parameter="cursor")
            start = ids.index(cursor)
        page = filtered[start : start + limit]
        payload: dict[str, Any] = {"type": "list", "items": page}
        if start + limit < len(filtered):
            payload["next_cursor"] = filtered[start + limit]["id"]
        return self._json(payload)

    @staticmethod
    def _matches(row: dict[str, Any], query: dict[str, str], filter_fields: tuple[str, ...]) -> bool:
        for field in filter_fields:
            value = query.get(field)
            if value is not None and str(row.get(field)) != value:
                return False
        created_at = str(row.get("created_at", ""))
        gte = query.get("created_at.gte")
        if gte and created_at < gte:
            return False
        lte = query.get("created_at.lte")
        if lte and created_at > lte:
            return False
        return True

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
