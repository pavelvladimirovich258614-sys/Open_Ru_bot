"""Minimal VK API client: token from the environment only, redacted actionable errors."""

from __future__ import annotations

import secrets
from collections.abc import Mapping
from typing import Any

import httpx

from agentsfera_mcp.runtime import (
    ConfigError,
    ConnectorError,
    api_error,
    create_http_client,
    network_error,
    optional_env,
    require_env,
)

TOKEN_ENV = "VK_ACCESS_TOKEN"
API_BASE_ENV = "VK_API_BASE"
API_VERSION_ENV = "VK_API_VERSION"
DEFAULT_API_BASE = "https://api.vk.ru/method"
DEFAULT_API_VERSION = "5.199"
USER_FIELDS = "screen_name,city"
GROUP_FIELDS = "members_count,description,status,site,city,verified"
RANDOM_ID_LIMIT = 2**31 - 1

_HINTS: dict[int, str] = {
    5: "user authorization failed: check VK_ACCESS_TOKEN",
    6: "VK limits request rate; wait and retry later",
    7: "the access token lacks the required permission",
    9: "too many similar actions; wait and retry later",
    14: "VK requires captcha; wait and retry later or reduce request rate",
    15: "access denied: check the identifiers and the token permissions",
    18: "the page or community was deleted or blocked",
    27: "the community access token is invalid: check VK_ACCESS_TOKEN",
    28: "the application access token is invalid: check VK_ACCESS_TOKEN",
    29: "the method rate limit is reached; wait and retry later",
    30: "the profile is private",
    100: "check the method parameters",
    113: "invalid user id: check user_ids",
    203: "access to the community is denied",
    900: "the user blacklisted the community, so the message was not sent",
    901: "the user has no dialog with the community, so the message was not sent",
    902: "the user's privacy settings disallow messages from the community",
    914: "the message text is too long",
    917: "the community has no access to this chat",
    925: "the community is not an administrator of this chat",
}

_HTTP_HINTS: dict[int, str] = {
    429: "VK limits request rate; wait and retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _form_value(value: Any) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    return str(value)


class VkClient:
    """VK API client; the access token never appears in results or error messages."""

    def __init__(
        self,
        *,
        token: str,
        api_base: str = DEFAULT_API_BASE,
        api_version: str = DEFAULT_API_VERSION,
        http: httpx.Client | None = None,
    ) -> None:
        if not token.strip():
            raise ConfigError(f"Environment variable {TOKEN_ENV} is not set")
        self._token = token.strip()
        self._api_base = api_base.rstrip("/") or DEFAULT_API_BASE
        self._version = api_version.strip() or DEFAULT_API_VERSION
        self._http = http or create_http_client()

    @classmethod
    def from_env(cls) -> VkClient:
        """Build a client from VK_ACCESS_TOKEN, optional VK_API_VERSION and optional VK_API_BASE."""
        token = require_env(
            TOKEN_ENV,
            hint=(
                "Create a community access key with the messages permission in the community settings "
                "and set VK_ACCESS_TOKEN to it."
            ),
        )
        return cls(
            token=token,
            api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE),
            api_version=optional_env(API_VERSION_ENV, DEFAULT_API_VERSION),
        )

    def close(self) -> None:
        self._http.close()

    def call(self, method: str, params: Mapping[str, Any] | None = None) -> Any:
        """Call a VK API method with POST form data and return the ``response`` field; raise ConnectorError otherwise."""
        url = f"{self._api_base}/{method}"
        form = {key: _form_value(value) for key, value in (params or {}).items() if value is not None}
        form["v"] = self._version
        # The access token travels only in the Authorization header; every error passes it through redact.
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            response = self._http.post(url, data=form, headers=headers)
        except httpx.HTTPError as exc:
            raise network_error("VK", method, exc, secrets=[self._token], target=self._api_base) from None
        payload = _json_or_none(response)
        if isinstance(payload, dict) and "error" in payload:
            error = payload["error"]
            if isinstance(error, Mapping):
                code = error.get("error_code")
                status = code if isinstance(code, int) and not isinstance(code, bool) else response.status_code
                detail = str(error.get("error_msg") or "request failed")
            else:
                status = response.status_code
                detail = str(error or "request failed")
            raise api_error("VK", status, detail, secrets=[self._token], hint=_HINTS.get(status))
        if isinstance(payload, dict) and "response" in payload:
            return payload["response"]
        reason = response.reason_phrase or "no status text"
        if payload is None:
            detail = f"unexpected non-JSON response ({reason})"
        else:
            detail = f"unexpected response without response or error fields ({reason})"
        raise api_error("VK", response.status_code, detail, secrets=[self._token], hint=_HTTP_HINTS.get(response.status_code))

    def get_me(self) -> dict[str, Any]:
        users = self._expect_users("users.get", self.call("users.get", {"fields": USER_FIELDS}))
        if not users:
            raise ConnectorError("VK API returned an empty users.get result")
        return users[0]

    def get_user(self, user_ids: str) -> list[dict[str, Any]]:
        result = self.call("users.get", {"user_ids": user_ids, "fields": USER_FIELDS})
        return self._expect_users("users.get", result)

    def send_message(
        self,
        *,
        message: str,
        peer_id: int | None = None,
        user_id: int | None = None,
        random_id: int | None = None,
        dont_parse_links: bool = False,
        disable_mentions: bool = False,
    ) -> int:
        if (peer_id is None) == (user_id is None):
            raise ConnectorError("VK send_message needs exactly one of peer_id or user_id")
        if not message:
            raise ConnectorError("VK send_message needs a non-empty message")
        params: dict[str, Any] = {
            "message": message,
            "random_id": random_id if random_id is not None else secrets.randbelow(RANDOM_ID_LIMIT) + 1,
        }
        if peer_id is not None:
            params["peer_id"] = peer_id
        else:
            params["user_id"] = user_id
        if dont_parse_links:
            params["dont_parse_links"] = True
        if disable_mentions:
            params["disable_mentions"] = True
        result = self.call("messages.send", params)
        if not isinstance(result, int) or isinstance(result, bool):
            raise ConnectorError("VK API returned an unexpected messages.send result")
        return result

    def get_group(self, group_id: str) -> dict[str, Any]:
        result = self.call("groups.getById", {"group_id": group_id, "fields": GROUP_FIELDS})
        groups: Any = None
        if isinstance(result, list):
            groups = result
        elif isinstance(result, dict):
            if isinstance(result.get("groups"), list):
                groups = result["groups"]
            elif isinstance(result.get("items"), list):
                groups = result["items"]
        if not isinstance(groups, list):
            raise ConnectorError("VK API returned an unexpected groups.getById result")
        group = next((item for item in groups if isinstance(item, dict)), None)
        if group is None:
            raise ConnectorError(f"VK API returned no group for {group_id}")
        return group

    def _expect_users(self, method: str, result: Any) -> list[dict[str, Any]]:
        if not isinstance(result, list) or not all(isinstance(item, dict) for item in result):
            raise ConnectorError(f"VK API returned an unexpected {method} result")
        return result
