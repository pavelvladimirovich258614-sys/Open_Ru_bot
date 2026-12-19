"""Minimal Yandex Disk REST API client: OAuth token from the environment only, redacted actionable errors."""

from __future__ import annotations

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

TOKEN_ENV = "YANDEX_DISK_TOKEN"
API_BASE_ENV = "YANDEX_DISK_API_BASE"
DEFAULT_API_BASE = "https://cloud-api.yandex.net/v1/disk"
DEFAULT_LIST_LIMIT = 20
MAX_LIST_LIMIT = 100
DEFAULT_ROOT_PATH = "disk:/"
RESOURCES_PATH = "/resources"
DOWNLOAD_PATH = "/resources/download"

_HINTS: dict[int, str] = {
    400: "check the request parameters, for example path, limit or offset",
    401: "check YANDEX_DISK_TOKEN: the OAuth token is missing, expired or invalid",
    403: "the token has no access to this resource; Yandex Disk OAuth apps need the cloud_api:disk.read scope",
    404: "check the path and YANDEX_DISK_API_BASE: the resource was not found",
    406: "the resource cannot be represented in the requested format",
    409: "the resource conflicts with another resource on the disk",
    423: "Yandex Disk is under maintenance: only viewing and downloading are available",
    429: "Yandex Disk rate limit exceeded; wait and retry later",
    502: "Yandex Disk service error; retry later",
    503: "Yandex Disk service is temporarily unavailable; retry later",
    504: "Yandex Disk service error; retry later",
    507: "Yandex Disk storage quota exceeded",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _describe_error(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    code = payload.get("error")
    code = code.strip() if isinstance(code, str) and code.strip() else None
    text = None
    for key in ("message", "description"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            text = value.strip()
            break
    if code and text:
        return f"{code}: {text}"
    return text or code


class YandexDiskClient:
    """Yandex Disk REST API client; the OAuth token never appears in results or error messages."""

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
        self._api_base = api_base.strip().rstrip("/") or DEFAULT_API_BASE
        self._http = http or create_http_client()

    @classmethod
    def from_env(cls) -> YandexDiskClient:
        """Build a client from YANDEX_DISK_TOKEN and optional YANDEX_DISK_API_BASE."""
        token = require_env(
            TOKEN_ENV,
            hint=(
                "Create an OAuth app with Yandex Disk access (cloud_api:disk.read) "
                "and set YANDEX_DISK_TOKEN to the issued token."
            ),
        )
        return cls(token=token, api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE))

    def close(self) -> None:
        self._http.close()

    def get(self, path: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Perform a GET request and return the JSON object; raise ConnectorError with a redacted message otherwise."""
        url = f"{self._api_base}{path}"
        query = {key: value for key, value in (params or {}).items() if value is not None}
        # Yandex Disk REST API expects the OAuth scheme (Authorization: OAuth <token>); the token never goes into the URL.
        headers = {"Authorization": f"OAuth {self._token}"}
        try:
            response = self._http.get(url, params=query or None, headers=headers)
        except httpx.HTTPError as exc:
            raise network_error("Yandex Disk", path, exc, secrets=[self._token], target=self._api_base) from None
        payload = _json_or_none(response)
        reason = response.reason_phrase or "no status text"
        detail = _describe_error(payload)
        if detail is not None or response.status_code >= 400:
            if detail is None:
                detail = (
                    f"unexpected non-JSON response ({reason})"
                    if payload is None
                    else f"request failed ({reason})"
                )
            raise api_error(
                "Yandex Disk",
                response.status_code,
                detail,
                secrets=[self._token],
                hint=_HINTS.get(response.status_code),
            )
        if not isinstance(payload, dict):
            detail = (
                f"unexpected non-JSON response ({reason})"
                if payload is None
                else f"unexpected response without a JSON object ({reason})"
            )
            raise api_error("Yandex Disk", response.status_code, detail, secrets=[self._token])
        return payload

    def get_disk_info(self) -> dict[str, Any]:
        payload = self.get("/")
        if not all(_is_int(payload.get(field)) for field in ("total_space", "used_space", "trash_size")):
            raise ConnectorError("Yandex Disk API returned an unexpected / response")
        return payload

    def list_resources(
        self,
        *,
        path: str = DEFAULT_ROOT_PATH,
        limit: int = DEFAULT_LIST_LIMIT,
        offset: int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"path": path, "limit": limit}
        if offset is not None:
            params["offset"] = offset
        payload = self.get(RESOURCES_PATH, params)
        embedded = payload.get("_embedded")
        if embedded is None:
            if payload.get("type") == "dir":
                return payload
            raise ConnectorError(f"Yandex Disk API returned an unexpected {RESOURCES_PATH} response")
        items = embedded.get("items") if isinstance(embedded, dict) else None
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ConnectorError(f"Yandex Disk API returned an unexpected {RESOURCES_PATH} response")
        return payload

    def get_resource_meta(self, path: str) -> dict[str, Any]:
        payload = self.get(RESOURCES_PATH, {"path": path})
        if not isinstance(payload.get("path"), str) or not isinstance(payload.get("type"), str):
            raise ConnectorError(f"Yandex Disk API returned an unexpected {RESOURCES_PATH} response")
        return payload

    def get_download_link(self, path: str) -> dict[str, Any]:
        payload = self.get(DOWNLOAD_PATH, {"path": path})
        href = payload.get("href")
        if not isinstance(href, str) or not href.strip():
            raise ConnectorError(f"Yandex Disk API returned an unexpected {DOWNLOAD_PATH} response")
        return payload
