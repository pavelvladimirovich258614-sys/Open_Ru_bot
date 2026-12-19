"""Loopback fake of the VK API used by the offline tests."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs

TEST_TOKEN = "vk1.a.TEST-secret-access-token-abc"
CURRENT_USER_ID = 1001
SENT_MESSAGE_ID = 12345

USERS: dict[int, dict[str, Any]] = {
    1001: {
        "id": 1001,
        "first_name": "Ivan",
        "last_name": "Petrov",
        "screen_name": "ivan_test",
        "city": {"id": 1, "title": "Москва"},
        "is_closed": False,
        "can_access_closed": True,
        "verified": 1,
    },
    1002: {
        "id": 1002,
        "first_name": "Maria",
        "last_name": "Sidorova",
        "screen_name": "maria_test",
        "city": {"id": 2, "title": "Санкт-Петербург"},
        "is_closed": False,
        "can_access_closed": True,
    },
}

GROUP: dict[str, Any] = {
    "id": 555,
    "name": "AgentSfera Test Community",
    "screen_name": "agentsfera_test",
    "type": "group",
    "is_closed": 0,
    "members_count": 123,
    "description": "Test community for offline connector tests",
    "status": "Test status",
    "site": "https://example.invalid",
    "city": {"id": 1, "title": "Москва"},
    "verified": 0,
}


def user_for(identifier: str) -> dict[str, Any] | None:
    if identifier.isdigit():
        return USERS.get(int(identifier))
    return next((user for user in USERS.values() if user["screen_name"] == identifier), None)


def group_for(identifier: str) -> dict[str, Any] | None:
    if identifier in {"555", "agentsfera_test"}:
        return dict(GROUP)
    return None


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    form: dict[str, str]
    headers: dict[str, str]


class FakeVkServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the VK API shape."""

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
        return f"http://{host}:{port}/method"

    def start(self) -> FakeVkServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeVkServer:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(self, method: str, *, status: int, body: str) -> None:
        """Return a raw body for one API method instead of the canned response."""
        self.overrides[method] = (status, body)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str]:
        return status, json.dumps(payload, ensure_ascii=False)

    @staticmethod
    def _error(code: int, message: str) -> tuple[int, str]:
        return 200, json.dumps({"error": {"error_code": code, "error_msg": message}}, ensure_ascii=False)

    def handle(self, http_method: str, raw_path: str, raw_body: bytes, headers: dict[str, str]) -> tuple[int, str]:
        form = {
            key: values[-1]
            for key, values in parse_qs(raw_body.decode("utf-8", errors="replace"), keep_blank_values=True).items()
        }
        with self._lock:
            self.requests.append(RecordedRequest(http_method, raw_path, form, headers))
        if not raw_path.startswith("/method/"):
            return self._json({"error": {"error_code": 3, "error_msg": "Unknown method passed"}})
        method = raw_path.removeprefix("/method/")
        if headers.get("authorization") != f"Bearer {self.token}":
            return self._error(5, "User authorization failed: invalid access_token (4).")
        if http_method != "POST":
            return self._error(8, "Invalid request: POST is required in tests")
        if not form.get("v"):
            return self._error(8, "Invalid request: v is required")
        with self._lock:
            override = self.overrides.get(method)
        if override is not None:
            return override
        if method == "users.get":
            return self._users(form)
        if method == "messages.send":
            return self._send_message(form)
        if method == "groups.getById":
            return self._group(form)
        return self._error(3, "Unknown method passed")

    def _users(self, form: dict[str, str]) -> tuple[int, str]:
        raw_ids = form.get("user_ids")
        if raw_ids is None:
            return self._json({"response": [dict(USERS[CURRENT_USER_ID])]})
        users: list[dict[str, Any]] = []
        for identifier in [part.strip() for part in raw_ids.split(",") if part.strip()]:
            user = user_for(identifier)
            if user is None:
                return self._error(113, "Invalid user id")
            users.append(dict(user))
        if not users:
            return self._error(100, "One of the parameters specified was missing or invalid: user_ids is empty")
        return self._json({"response": users})

    def _send_message(self, form: dict[str, str]) -> tuple[int, str]:
        has_peer = "peer_id" in form
        has_user = "user_id" in form
        if has_peer == has_user:
            return self._error(100, "One of the parameters specified was missing or invalid: peer_id or user_id is required")
        random_id = form.get("random_id", "")
        if not random_id.isdigit() or not 1 <= int(random_id) <= 2**31 - 1:
            return self._error(100, "One of the parameters specified was missing or invalid: random_id is invalid")
        message = form.get("message", "")
        if not message:
            return self._error(100, "One of the parameters specified was missing or invalid: message is empty")
        if len(message) > 9000:
            return self._error(914, "Message is too long")
        if has_user:
            if not form["user_id"].isdigit():
                return self._error(100, "One of the parameters specified was missing or invalid: user_id is invalid")
            if form["user_id"] == "999999":
                return self._error(901, "Can't send messages for users without dialogs")
        elif not form["peer_id"].lstrip("-").isdigit():
            return self._error(100, "One of the parameters specified was missing or invalid: peer_id is invalid")
        return self._json({"response": SENT_MESSAGE_ID})

    def _group(self, form: dict[str, str]) -> tuple[int, str]:
        group_id = form.get("group_id") or form.get("group_ids")
        if not group_id:
            return self._error(100, "One of the parameters specified was missing or invalid: group_id is required")
        group = group_for(group_id.split(",")[0].strip())
        if group is None:
            return self._error(100, "One of the parameters specified was missing or invalid: group_id is incorrect")
        return self._json({"response": {"groups": [group], "profiles": []}})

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
