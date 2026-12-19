"""Minimal MAX Bot API client: token from the environment only, redacted actionable errors."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx

from agentsfera_mcp.runtime import (
    DEFAULT_READ_TIMEOUT,
    ConfigError,
    ConnectorError,
    api_error,
    create_http_client,
    default_timeout,
    network_error,
    optional_env,
    require_env,
)

TOKEN_ENV = "MAX_BOT_TOKEN"
API_BASE_ENV = "MAX_API_BASE"
DEFAULT_API_BASE = "https://platform-api2.max.ru"
LONG_POLL_MARGIN = 10.0
DEFAULT_POLL_TIMEOUT = 30

_HINTS: dict[int, str] = {
    400: "check the arguments, for example user_id, chat_id, text and format",
    401: "check MAX_BOT_TOKEN",
    403: "the bot has no access to this chat or user: the user may have blocked the bot, or the bot lacks administrator rights",
    404: "the chat or resource was not found; check the chat_id",
    405: "long polling is unavailable: it cannot be used together with a webhook subscription",
    429: "MAX limits request rate; wait and retry later",
    500: "MAX service error; retry later",
    503: "MAX service is unavailable; retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _error_hint(status: int) -> str | None:
    return _HINTS.get(status)


def _error_detail(payload: Any, response: httpx.Response) -> str:
    reason = response.reason_phrase or "no status text"
    if isinstance(payload, dict):
        parts = [str(payload[key]) for key in ("code", "message") if payload.get(key)]
        if parts:
            return ": ".join(parts)
        return f"unexpected response without error details ({reason})"
    if payload is None:
        return f"unexpected non-JSON response ({reason})"
    return f"unexpected response body ({reason})"


class MaxClient:
    """MAX Bot API client; the bot token never appears in results or error messages."""

    def __init__(
        self,
        *,
        token: str,
        api_base: str = DEFAULT_API_BASE,
        http: httpx.Client | None = None,
    ) -> None:
        if not token.strip():
            raise ConfigError(f"Environment variable {TOKEN_ENV} is not set")
        self._token = token.strip()
        self._api_base = api_base.rstrip("/") or DEFAULT_API_BASE
        self._http = http or create_http_client()

    @classmethod
    def from_env(cls) -> MaxClient:
        """Build a client from MAX_BOT_TOKEN and optional MAX_API_BASE."""
        token = require_env(
            TOKEN_ENV,
            hint=(
                "Create a bot in MAX for Business (https://business.max.ru/self), open Chat bots -> Settings "
                "and set MAX_BOT_TOKEN to the issued token."
            ),
        )
        return cls(token=token, api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE))

    def close(self) -> None:
        self._http.close()

    def call(
        self,
        operation: str,
        *,
        http_method: str = "GET",
        path: str,
        params: Mapping[str, Any] | None = None,
        json_body: Mapping[str, Any] | None = None,
        read_timeout: float | None = None,
    ) -> dict[str, Any]:
        """Call MAX Bot API method ``operation`` and return its JSON object; raise ConnectorError otherwise."""
        url = f"{self._api_base}{path}"
        query = {key: value for key, value in (params or {}).items() if value is not None}
        timeout = default_timeout(read_timeout) if read_timeout is not None else None
        # The token travels only in the Authorization header; every error passes it through redact.
        headers = {"Authorization": self._token}
        try:
            response = self._http.request(
                http_method,
                url,
                params=query or None,
                json=json_body,
                headers=headers,
                timeout=timeout,
            )
        except httpx.HTTPError as exc:
            raise network_error("MAX", operation, exc, secrets=[self._token], target=self._api_base) from None
        payload = _json_or_none(response)
        failed = response.status_code >= 400 or (isinstance(payload, dict) and payload.get("success") is False)
        if failed:
            detail = _error_detail(payload, response)
            raise api_error("MAX", response.status_code, detail, secrets=[self._token], hint=_error_hint(response.status_code))
        if not isinstance(payload, dict):
            raise ConnectorError(f"MAX API returned an unexpected {operation} result")
        return payload

    def get_me(self) -> dict[str, Any]:
        return self.call("GET /me", path="/me")

    def send_message(
        self,
        *,
        text: str,
        user_id: int | None = None,
        chat_id: int | None = None,
        notify: bool = True,
        format: str | None = None,
        disable_link_preview: bool = False,
    ) -> dict[str, Any]:
        if (user_id is None) == (chat_id is None):
            raise ConnectorError("MAX send_message needs exactly one of user_id or chat_id")
        params: dict[str, Any] = {}
        if user_id is not None:
            params["user_id"] = user_id
        if chat_id is not None:
            params["chat_id"] = chat_id
        if disable_link_preview:
            params["disable_link_preview"] = True
        body: dict[str, Any] = {"text": text}
        if not notify:
            body["notify"] = False
        if format is not None:
            body["format"] = format
        payload = self.call("POST /messages", http_method="POST", path="/messages", params=params, json_body=body)
        message = payload.get("message")
        if not isinstance(message, dict):
            raise ConnectorError("MAX API returned an unexpected POST /messages result")
        return message

    def get_chat(self, chat_id: int) -> dict[str, Any]:
        return self.call(f"GET /chats/{chat_id}", path=f"/chats/{chat_id}")

    def get_chat_members(
        self,
        chat_id: int,
        *,
        marker: int | None = None,
        count: int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if marker is not None:
            params["marker"] = marker
        if count is not None:
            params["count"] = count
        payload = self.call(f"GET /chats/{chat_id}/members", path=f"/chats/{chat_id}/members", params=params)
        if not isinstance(payload.get("members"), list):
            raise ConnectorError("MAX API returned an unexpected GET /chats/{chatId}/members result")
        return payload

    def get_updates(
        self,
        *,
        marker: int | None = None,
        limit: int | None = None,
        timeout: int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if marker is not None:
            params["marker"] = marker
        if limit is not None:
            params["limit"] = limit
        if timeout is not None:
            params["timeout"] = timeout
        poll_timeout = timeout if timeout is not None else DEFAULT_POLL_TIMEOUT
        read_timeout = DEFAULT_READ_TIMEOUT + LONG_POLL_MARGIN + poll_timeout
        payload = self.call("GET /updates", path="/updates", params=params, read_timeout=read_timeout)
        if not isinstance(payload.get("updates"), list):
            raise ConnectorError("MAX API returned an unexpected GET /updates result")
        return payload
