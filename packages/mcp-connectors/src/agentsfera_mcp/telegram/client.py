"""Minimal Telegram Bot API client: token from the environment only, redacted actionable errors."""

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

TOKEN_ENV = "TELEGRAM_BOT_TOKEN"
API_BASE_ENV = "TELEGRAM_API_BASE"
DEFAULT_API_BASE = "https://api.telegram.org"
LONG_POLL_MARGIN = 10.0

_HINTS: dict[int, str] = {
    400: "check the arguments, for example chat_id and parse_mode",
    401: "check TELEGRAM_BOT_TOKEN",
    403: "the bot has no access to this chat: it may have been blocked or removed from the chat",
    404: "check TELEGRAM_API_BASE and TELEGRAM_BOT_TOKEN",
    409: "a webhook or another getUpdates call is active for this bot",
    429: "Telegram limits request rate; wait and retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _error_hint(status: int) -> str | None:
    return _HINTS.get(status)


def _retry_after(payload: Mapping[str, Any]) -> int | None:
    parameters = payload.get("parameters")
    if isinstance(parameters, Mapping):
        value = parameters.get("retry_after")
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


class TelegramClient:
    """Telegram Bot API client; the bot token never appears in results or error messages."""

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
    def from_env(cls) -> TelegramClient:
        """Build a client from TELEGRAM_BOT_TOKEN and optional TELEGRAM_API_BASE."""
        token = require_env(
            TOKEN_ENV,
            hint="Create a bot in @BotFather and set TELEGRAM_BOT_TOKEN to the issued token.",
        )
        return cls(token=token, api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE))

    def close(self) -> None:
        self._http.close()

    def call(self, method: str, params: Mapping[str, Any] | None = None, *, read_timeout: float | None = None) -> Any:
        """Call a Bot API method and return the ``result`` field; raise ConnectorError otherwise."""
        url = f"{self._api_base}/bot{self._token}/{method}"
        timeout = default_timeout(read_timeout) if read_timeout is not None else None
        try:
            response = self._http.post(url, json=dict(params or {}), timeout=timeout)
        except httpx.HTTPError as exc:
            raise network_error("Telegram", method, exc, secrets=[self._token], target=self._api_base) from None
        payload = _json_or_none(response)
        if isinstance(payload, dict) and payload.get("ok") is True:
            return payload.get("result")
        if isinstance(payload, dict) and payload.get("ok") is False:
            status = payload.get("error_code") if isinstance(payload.get("error_code"), int) else response.status_code
            detail = str(payload.get("description") or response.reason_phrase or "request failed")
            retry_after = _retry_after(payload)
            if retry_after is not None and "retry after" not in detail.lower():
                detail = f"{detail}; retry after {retry_after}s"
            raise api_error("Telegram", status, detail, secrets=[self._token], hint=_error_hint(status))
        reason = response.reason_phrase or "no status text"
        if payload is None:
            detail = f"unexpected non-JSON response ({reason})"
        else:
            detail = f"unexpected response without ok flag ({reason})"
        raise api_error("Telegram", response.status_code, detail, secrets=[self._token], hint=_error_hint(response.status_code))

    def get_me(self) -> dict[str, Any]:
        return self._expect_dict("getMe", self.call("getMe"))

    def send_message(
        self,
        *,
        chat_id: str,
        text: str,
        parse_mode: str | None = None,
        disable_notification: bool = False,
        disable_web_page_preview: bool = False,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"chat_id": chat_id, "text": text}
        if parse_mode is not None:
            params["parse_mode"] = parse_mode
        if disable_notification:
            params["disable_notification"] = True
        if disable_web_page_preview:
            params["disable_web_page_preview"] = True
        return self._expect_dict("sendMessage", self.call("sendMessage", params))

    def get_chat(self, chat_id: str) -> dict[str, Any]:
        return self._expect_dict("getChat", self.call("getChat", {"chat_id": chat_id}))

    def get_updates(
        self,
        *,
        offset: int | None = None,
        limit: int | None = None,
        timeout: int | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if offset is not None:
            params["offset"] = offset
        if limit is not None:
            params["limit"] = limit
        if timeout is not None:
            params["timeout"] = timeout
        read_timeout = DEFAULT_READ_TIMEOUT + LONG_POLL_MARGIN + (timeout or 0)
        result = self.call("getUpdates", params, read_timeout=read_timeout)
        if not isinstance(result, list):
            raise ConnectorError("Telegram API returned an unexpected getUpdates result")
        return [item for item in result if isinstance(item, dict)]

    def _expect_dict(self, method: str, result: Any) -> dict[str, Any]:
        if not isinstance(result, dict):
            raise ConnectorError(f"Telegram API returned an unexpected {method} result")
        return result
