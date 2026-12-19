"""Minimal amoCRM API v4 client: token and portal URL from the environment only, redacted actionable errors."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

import httpx

from agentsfera_mcp.runtime import (
    ConfigError,
    ConnectorError,
    api_error,
    create_http_client,
    network_error,
    require_env,
)

TOKEN_ENV = "AMOCRM_ACCESS_TOKEN"
BASE_URL_ENV = "AMOCRM_BASE_URL"
BASE_URL_EXAMPLE = "https://example.amocrm.ru"
API_PREFIX = "/api/v4"
DEFAULT_LIST_LIMIT = 20
MAX_LIST_LIMIT = 50
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

_HINTS: dict[int, str] = {
    400: "check the request parameters",
    401: "check AMOCRM_ACCESS_TOKEN: the token is invalid or expired",
    402: "the amoCRM account subscription is not paid",
    403: "access denied: check the token's scopes and the account IP whitelist",
    404: "check AMOCRM_BASE_URL, the resource path and the entity id",
    429: "amoCRM limits request rate; wait and retry later",
    500: "amoCRM service error; retry later",
    502: "amoCRM service error; retry later",
    503: "amoCRM service error; retry later",
    504: "amoCRM service error; retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _normalize_base_url(value: str) -> str:
    raw = value.strip().rstrip("/")
    parts = urlsplit(raw)
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    valid = (
        bool(parts.netloc)
        and not parts.username
        and not parts.password
        and not parts.path
        and not parts.query
        and not parts.fragment
        and (scheme == "https" or (scheme == "http" and host in _LOOPBACK_HOSTS))
    )
    if not valid:
        raise ConfigError(
            f"{BASE_URL_ENV} must be an https portal URL like {BASE_URL_EXAMPLE} "
            "(http is allowed only for loopback test servers)"
        )
    return f"{scheme}://{parts.netloc}"


def _describe_problem(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    parts: list[str] = []
    detail = payload.get("detail")
    if isinstance(detail, str) and detail.strip():
        parts.append(detail.strip())
    for group in payload.get("validation-errors") or []:
        if not isinstance(group, dict):
            continue
        for error in group.get("errors") or []:
            if not isinstance(error, dict):
                continue
            text = error.get("detail")
            if not isinstance(text, str) or not text.strip():
                continue
            path = error.get("path")
            parts.append(f"{path}: {text.strip()}" if isinstance(path, str) and path else text.strip())
    if not parts:
        title = payload.get("title")
        if isinstance(title, str) and title.strip():
            parts.append(title.strip())
    return "; ".join(parts) or None


class AmoCRMClient:
    """amoCRM API v4 client; the access token never appears in results or error messages."""

    def __init__(self, *, token: str, base_url: str, http: httpx.Client | None = None) -> None:
        if not token.strip():
            raise ConfigError(f"Environment variable {TOKEN_ENV} is not set")
        self._token = token.strip()
        self._base_url = _normalize_base_url(base_url)
        self._http = http or create_http_client()

    @classmethod
    def from_env(cls) -> AmoCRMClient:
        """Build a client from AMOCRM_ACCESS_TOKEN and AMOCRM_BASE_URL (the portal origin)."""
        token = require_env(
            TOKEN_ENV,
            hint=(
                "Create an integration in amoCRM, issue a long-lived access token and set "
                f"{TOKEN_ENV} to it."
            ),
        )
        base_url = require_env(
            BASE_URL_ENV,
            hint=f"Set {BASE_URL_ENV} to your amoCRM portal URL, for example {BASE_URL_EXAMPLE}.",
        )
        return cls(token=token, base_url=base_url)

    def close(self) -> None:
        self._http.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        allow_empty: bool = False,
    ) -> dict[str, Any] | None:
        url = f"{self._base_url}{API_PREFIX}{path}"
        query = {key: value for key, value in (params or {}).items() if value is not None}
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            response = self._http.request(method, url, params=query or None, headers=headers)
        except httpx.HTTPError as exc:
            raise network_error("amoCRM", path, exc, secrets=[self._token], target=self._base_url) from None
        if response.status_code == 204 and allow_empty:
            return None
        payload = _json_or_none(response)
        reason = response.reason_phrase or "no status text"
        if response.status_code >= 400:
            detail = _describe_problem(payload)
            if detail is None:
                detail = (
                    f"unexpected non-JSON response ({reason})"
                    if payload is None
                    else f"request failed ({reason})"
                )
            raise api_error(
                "amoCRM",
                response.status_code,
                detail,
                secrets=[self._token],
                hint=_HINTS.get(response.status_code),
            )
        if payload is None:
            raise api_error(
                "amoCRM",
                response.status_code,
                f"unexpected non-JSON response ({reason})",
                secrets=[self._token],
            )
        if not isinstance(payload, dict):
            raise api_error(
                "amoCRM",
                response.status_code,
                f"unexpected response without a JSON object ({reason})",
                secrets=[self._token],
            )
        return payload

    def get_account(self) -> dict[str, Any]:
        payload = self._request("GET", "/account")
        if not isinstance(payload, dict) or payload.get("id") is None:
            raise ConnectorError("amoCRM API returned an unexpected /account response")
        return payload

    def list_leads(
        self,
        *,
        search: str | None = None,
        page: int = 1,
        limit: int = DEFAULT_LIST_LIMIT,
    ) -> dict[str, Any]:
        return self._list("/leads", "leads", search=search, page=page, limit=limit)

    def get_lead(self, lead_id: int) -> dict[str, Any]:
        payload = self._request("GET", f"/leads/{lead_id}", allow_empty=True)
        if payload is None:
            raise ConnectorError(f"amoCRM returned no lead with id {lead_id}")
        if payload.get("id") is None:
            raise ConnectorError("amoCRM API returned an unexpected lead response")
        return payload

    def list_pipelines(self) -> dict[str, Any]:
        path = "/leads/pipelines"
        payload = self._request("GET", path)
        pipelines = self._embedded_list(payload, "pipelines")
        if pipelines is None:
            raise ConnectorError(f"amoCRM API returned an unexpected {API_PREFIX}{path} response")
        return payload

    def list_contacts(
        self,
        *,
        search: str | None = None,
        page: int = 1,
        limit: int = DEFAULT_LIST_LIMIT,
    ) -> dict[str, Any]:
        return self._list("/contacts", "contacts", search=search, page=page, limit=limit)

    def _list(
        self,
        path: str,
        key: str,
        *,
        search: str | None,
        page: int,
        limit: int,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"page": page, "limit": limit}
        if search:
            params["query"] = search
        payload = self._request("GET", path, params=params, allow_empty=True)
        if payload is None:
            return {"_page": page, "_embedded": {key: []}}
        if self._embedded_list(payload, key) is None:
            raise ConnectorError(f"amoCRM API returned an unexpected {API_PREFIX}{path} response")
        return payload

    @staticmethod
    def _embedded_list(payload: dict[str, Any], key: str) -> list[dict[str, Any]] | None:
        embedded = payload.get("_embedded")
        items = embedded.get(key) if isinstance(embedded, dict) else None
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            return None
        return items
