"""Loopback fake of the MAX Bot API used by the offline tests."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

TEST_TOKEN = "max-test-secret-token-abc"
BOT_ID = 7001
NEXT_MARKER = 900

BOT_PROFILE: dict[str, Any] = {
    "user_id": BOT_ID,
    "first_name": "Open_Ru_bot MAX Bot",
    "name": "Open_Ru_bot MAX Bot",
    "username": "openrubot_test_bot",
    "is_bot": True,
    "last_activity_time": 1737500130100,
    "description": "Test bot for offline connector tests",
}

MEMBERS: list[dict[str, Any]] = [
    {
        "user_id": 501,
        "first_name": "Ivan",
        "last_name": "Petrov",
        "is_bot": False,
        "last_activity_time": 1700000000000,
        "is_owner": True,
        "is_admin": True,
        "join_time": 1690000000000,
    },
    {
        "user_id": 502,
        "first_name": "Maria",
        "is_bot": False,
        "last_activity_time": 1700000050000,
        "is_owner": False,
        "is_admin": False,
        "join_time": 1690000100000,
    },
]

UPDATES: list[dict[str, Any]] = [
    {
        "update_type": "message_created",
        "timestamp": 1700000000000,
        "chat_id": 1001,
        "message": {
            "sender": {
                "user_id": 501,
                "first_name": "Ivan",
                "last_name": "Petrov",
                "is_bot": False,
                "last_activity_time": 1700000000000,
            },
            "recipient": {"chat_id": 1001, "chat_type": "chat"},
            "timestamp": 1700000000000,
            "body": {"mid": "mid.1", "seq": 10, "text": "Привет, бот"},
        },
    },
    {
        "update_type": "message_callback",
        "timestamp": 1700000100000,
        "chat_id": 501,
        "callback": {
            "timestamp": 1700000100000,
            "callback_id": "cb-1",
            "payload": "approve:42",
            "user": {"user_id": 502, "first_name": "Maria", "is_bot": False, "last_activity_time": 1700000100000},
        },
    },
]


def chat_for(chat_id: int) -> dict[str, Any] | None:
    if chat_id == 1001:
        return {
            "chat_id": 1001,
            "type": "chat",
            "status": "active",
            "title": "Test Group",
            "last_event_time": 1700000000000,
            "participants_count": 2,
            "owner_id": 501,
            "is_public": False,
            "link": "https://max.ru/chat/1001",
            "description": "MAX test chat",
        }
    if chat_id == 2002:
        return {
            "chat_id": 2002,
            "type": "channel",
            "status": "active",
            "title": "Test Channel",
            "participants_count": 10,
            "is_public": True,
            "link": "https://max.ru/channel/2002",
            "description": "MAX test channel",
        }
    if chat_id == 501:
        return {
            "chat_id": 501,
            "type": "dialog",
            "status": "active",
            "title": None,
            "participants_count": 2,
            "is_public": False,
            "description": "Dialog with Ivan",
            "dialog_with_user": {
                "user_id": 501,
                "first_name": "Ivan",
                "last_name": "Petrov",
                "is_bot": False,
                "last_activity_time": 1700000000000,
            },
        }
    return None


@dataclass
class RecordedRequest:
    http_method: str
    path: str
    query: dict[str, str]
    body: Any
    headers: dict[str, str]


class FakeMaxServer:
    """HTTP server on 127.0.0.1 with an ephemeral port that speaks the MAX Bot API shape."""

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

    def start(self) -> FakeMaxServer:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def __enter__(self) -> FakeMaxServer:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def override(self, path: str, *, status: int, body: str) -> None:
        """Return a raw body for one API path instead of the canned response."""
        self.overrides[path] = (status, body)

    @staticmethod
    def _json(payload: Any, status: int = 200) -> tuple[int, str]:
        return status, json.dumps(payload, ensure_ascii=False)

    def handle(self, http_method: str, raw_path: str, raw_body: bytes, headers: dict[str, str]) -> tuple[int, str]:
        split = urlsplit(raw_path)
        path = split.path
        query = {key: values[-1] for key, values in parse_qs(split.query, keep_blank_values=True).items()}
        try:
            body: Any = json.loads(raw_body.decode("utf-8")) if raw_body else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            body = None
        with self._lock:
            self.requests.append(RecordedRequest(http_method, path, query, body, headers))
            override = self.overrides.get(path)
        if headers.get("authorization") != self.token:
            return self._json({"code": "unauthorized", "message": "Invalid access token"}, status=401)
        if override is not None:
            return override
        if http_method == "GET" and path == "/me":
            return self._json(dict(self.bot))
        if http_method == "POST" and path == "/messages":
            return self._send_message(query, body)
        if http_method == "GET" and path.startswith("/chats/") and path.endswith("/members"):
            return self._members(path.removeprefix("/chats/").removesuffix("/members"), query)
        if http_method == "GET" and path.startswith("/chats/"):
            return self._chat(path.removeprefix("/chats/"))
        if http_method == "GET" and path == "/updates":
            limit = int(query["limit"]) if query.get("limit", "").isdigit() else len(self.updates)
            return self._json({"updates": list(self.updates[:limit]), "marker": NEXT_MARKER})
        return self._json({"code": "not.found", "message": "Resource not found"}, status=404)

    def _chat(self, raw_chat_id: str) -> tuple[int, str]:
        if not raw_chat_id.lstrip("-").isdigit():
            return self._json({"code": "proto.payload", "message": "chatId must be an integer"}, status=400)
        chat = chat_for(int(raw_chat_id))
        if chat is None:
            return self._json({"code": "not.found", "message": "Resource not found"}, status=404)
        return self._json(chat)

    def _members(self, raw_chat_id: str, query: dict[str, str]) -> tuple[int, str]:
        if not raw_chat_id.lstrip("-").isdigit():
            return self._json({"code": "proto.payload", "message": "chatId must be an integer"}, status=400)
        chat_id = int(raw_chat_id)
        if chat_for(chat_id) is None:
            return self._json({"code": "not.found", "message": "Resource not found"}, status=404)
        if chat_id == 2002:
            return self._json({"code": "chat.denied", "message": "Bot is not an administrator of the chat"}, status=403)
        count = int(query["count"]) if query.get("count", "").isdigit() else 20
        members = list(MEMBERS[:count])
        marker = NEXT_MARKER if len(members) < len(MEMBERS) else None
        return self._json({"members": members, "marker": marker})

    def _send_message(self, query: dict[str, str], body: Any) -> tuple[int, str]:
        if not isinstance(body, dict):
            return self._json({"code": "proto.payload", "message": "Request body must be a JSON object"}, status=400)
        text = body.get("text")
        if not isinstance(text, str) or not text:
            return self._json({"code": "proto.payload", "message": "text is required"}, status=400)
        if len(text) > 4000:
            return self._json({"code": "proto.payload", "message": "text is too long"}, status=400)
        if ("user_id" in query) == ("chat_id" in query):
            return self._json(
                {"code": "proto.payload", "message": "exactly one of user_id or chat_id is required"},
                status=400,
            )
        recipient: dict[str, Any]
        if "user_id" in query:
            if not query["user_id"].isdigit():
                return self._json({"code": "proto.payload", "message": "user_id must be an integer"}, status=400)
            recipient = {"user_id": int(query["user_id"]), "chat_type": "dialog"}
        else:
            if not query["chat_id"].lstrip("-").isdigit():
                return self._json({"code": "proto.payload", "message": "chat_id must be an integer"}, status=400)
            recipient = {"chat_id": int(query["chat_id"]), "chat_type": "chat"}
        message = {
            "sender": {
                "user_id": self.bot["user_id"],
                "first_name": self.bot["first_name"],
                "username": self.bot["username"],
                "is_bot": True,
            },
            "recipient": recipient,
            "timestamp": 1700000200000,
            "body": {"mid": "mid.sent.1", "seq": 11, "text": text},
        }
        return self._json({"message": message})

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
