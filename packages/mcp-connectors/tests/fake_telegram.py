"""Loopback fake of the Telegram Bot API used by the offline tests."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

TEST_TOKEN = "123456:TEST-secret_token-abc"
BOT_ID = 42

BOT_PROFILE: dict[str, Any] = {
    "id": BOT_ID,
    "is_bot": True,
    "first_name": "Open_Ru_bot Test",
    "username": "openrubot_test_bot",
    "can_join_groups": True,
    "can_read_all_group_messages": False,
    "supports_inline_queries": False,
}

UPDATES: list[dict[str, Any]] = [
    {
        "update_id": 700,
        "message": {
            "message_id": 11,
            "from": {"id": 501, "is_bot": False, "first_name": "Ivan", "username": "ivan_test"},
            "chat": {"id": 501, "type": "private", "first_name": "Ivan", "username": "ivan_test"},
            "date": 1700000000,
            "text": "Privet, bot",
        },
    },
    {
        "update_id": 701,
        "callback_query": {
            "id": "cb-1",
            "from": {"id": 502, "is_bot": False, "first_name": "Maria"},
            "data": "approve:42",
        },
    },
]


def chat_for(chat_id: str) -> dict[str, Any]:
    if chat_id.startswith("@"):
        return {"id": -1001234567890, "type": "channel", "title": "Test Channel", "username": chat_id[1:]}
    if chat_id.startswith("-100"):
        return {"id": int(chat_id), "type": "supergroup", "title": "Test Group"}
    return {"id": int(chat_id), "type": "private", "first_name": "Ivan", "username": "ivan_test"}


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    body: Any
    headers: dict[str, str]


class FakeTelegramServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the Telegram Bot API shape."""

    def __init__(self, token: str = TEST_TOKEN) -> None:
        self.token = token
        self.bot: dict[str, Any] = dict(BOT_PROFILE)
        self.updates: list[dict[str, Any]] = [dict(item) for item in UPDATES]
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
        return f"/bot{self.token}/"

    def start(self) -> FakeTelegramServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeTelegramServer:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(self, method: str, *, status: int, body: str) -> None:
        """Return a raw body for one Telegram method instead of the canned response."""
        self.overrides[method] = (status, body)

    def handle(self, http_method: str, path: str, raw_body: bytes, headers: dict[str, str]) -> tuple[int, str]:
        try:
            body: Any = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            body = None
        with self._lock:
            self.requests.append(RecordedRequest(http_method, path, body, headers))
            override = self.overrides.get(path.removeprefix(self.prefix)) if path.startswith(self.prefix) else None
        if not path.startswith(self.prefix):
            return 404, json.dumps({"ok": False, "error_code": 404, "description": "Not Found"})
        method = path.removeprefix(self.prefix)
        if override is not None:
            return override
        if http_method != "POST" or not isinstance(body, dict):
            return 400, json.dumps({"ok": False, "error_code": 400, "description": "Bad Request: expected a JSON object"})
        return 200, json.dumps(self.dispatch(method, body), ensure_ascii=False)

    def dispatch(self, method: str, body: dict[str, Any]) -> dict[str, Any]:
        if method == "getMe":
            return {"ok": True, "result": dict(self.bot)}
        if method == "sendMessage":
            return {"ok": True, "result": self._sent_message(body)}
        if method == "getChat":
            chat = self._chat_or_error(body)
            if isinstance(chat, dict) and "ok" in chat:
                return chat
            return {"ok": True, "result": chat}
        if method == "getUpdates":
            return {"ok": True, "result": list(self.updates)}
        return {"ok": False, "error_code": 404, "description": "Not Found"}

    def _chat_or_error(self, body: dict[str, Any]) -> dict[str, Any]:
        try:
            return chat_for(str(body.get("chat_id", "")))
        except ValueError:
            return {"ok": False, "error_code": 400, "description": "Bad Request: chat not found"}

    def _sent_message(self, body: dict[str, Any]) -> Any:
        chat = self._chat_or_error(body)
        if "ok" in chat:
            return chat
        return {
            "message_id": 1001,
            "from": {
                "id": self.bot["id"],
                "is_bot": True,
                "first_name": self.bot["first_name"],
                "username": self.bot["username"],
            },
            "chat": chat,
            "date": 1700000100,
            "text": body.get("text", ""),
        }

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
