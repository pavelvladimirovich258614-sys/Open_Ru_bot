"""Minimal MoySklad JSON API 1.2 client: token from the environment only, redacted actionable errors."""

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

TOKEN_ENV = "MOYSKLAD_TOKEN"
API_BASE_ENV = "MOYSKLAD_API_BASE"
DEFAULT_API_BASE = "https://api.moysklad.ru/api/remap/1.2"
DEFAULT_LIST_LIMIT = 20
MAX_LIST_LIMIT = 100
EMPLOYEE_PATH = "/context/employee"
PRODUCT_PATH = "/entity/product"
STOCK_PATH = "/report/stock/all"
COUNTERPARTY_PATH = "/entity/counterparty"

_HINTS: dict[int, str] = {
    400: "check the request parameters",
    401: "check MOYSKLAD_TOKEN: the token is invalid, revoked or the employee is blocked",
    403: "the employee has no permission for this operation in MoySklad",
    404: "check MOYSKLAD_API_BASE, the resource path and the entity id",
    409: "the entity was changed or deleted concurrently; retry the request",
    412: "one or more request parameters are invalid: check the tool arguments",
    413: "the request is too large; reduce the batch size",
    415: "MoySklad requires Accept-Encoding: gzip; the connector sends it, so check any proxy in front of the API",
    429: "MoySklad rate limit exceeded; wait and retry later",
    500: "MoySklad service error; retry later",
    502: "MoySklad service error; retry later",
    503: "MoySklad service error; retry later",
    504: "MoySklad service error; retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _describe_errors(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    errors = payload.get("errors")
    if not isinstance(errors, list):
        return None
    parts: list[str] = []
    for error in errors:
        if not isinstance(error, dict):
            continue
        message = str(error.get("error") or "").strip() or "request failed"
        code = error.get("code")
        if isinstance(code, int) and not isinstance(code, bool):
            parts.append(f"[{code}] {message}")
        else:
            parts.append(message)
    return "; ".join(parts) or None


class MoySkladClient:
    """MoySklad JSON API 1.2 client; the access token never appears in results or error messages."""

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
    def from_env(cls) -> MoySkladClient:
        """Build a client from MOYSKLAD_TOKEN and optional MOYSKLAD_API_BASE."""
        token = require_env(
            TOKEN_ENV,
            hint="Create an access token for an employee in MoySklad settings and set MOYSKLAD_TOKEN to it.",
        )
        return cls(token=token, api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE))

    def close(self) -> None:
        self._http.close()

    def get(self, path: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Perform a GET request and return the JSON object; raise ConnectorError with a redacted message otherwise."""
        url = f"{self._api_base}{path}"
        query = {key: value for key, value in (params or {}).items() if value is not None}
        # MoySklad rejects requests without Accept-Encoding: gzip with HTTP 415; the token travels only in Authorization.
        headers = {"Authorization": f"Bearer {self._token}", "Accept-Encoding": "gzip"}
        try:
            response = self._http.get(url, params=query or None, headers=headers)
        except httpx.HTTPError as exc:
            raise network_error("MoySklad", path, exc, secrets=[self._token], target=self._api_base) from None
        payload = _json_or_none(response)
        reason = response.reason_phrase or "no status text"
        detail = _describe_errors(payload)
        if detail is not None or response.status_code >= 400:
            if detail is None:
                detail = (
                    f"unexpected non-JSON response ({reason})"
                    if payload is None
                    else f"request failed ({reason})"
                )
            raise api_error(
                "MoySklad",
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
            raise api_error("MoySklad", response.status_code, detail, secrets=[self._token])
        return payload

    def whoami(self) -> dict[str, Any]:
        payload = self.get(EMPLOYEE_PATH)
        if not payload.get("id"):
            raise ConnectorError(f"MoySklad API returned an unexpected {EMPLOYEE_PATH} response")
        return payload

    def list_products(
        self,
        *,
        search: str | None = None,
        limit: int = DEFAULT_LIST_LIMIT,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._list(PRODUCT_PATH, search=search, limit=limit, offset=offset)

    def get_stock(
        self,
        *,
        search: str | None = None,
        limit: int = DEFAULT_LIST_LIMIT,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._list(STOCK_PATH, search=search, limit=limit, offset=offset)

    def list_counterparties(
        self,
        *,
        search: str | None = None,
        limit: int = DEFAULT_LIST_LIMIT,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._list(COUNTERPARTY_PATH, search=search, limit=limit, offset=offset)

    def _list(self, path: str, *, search: str | None, limit: int, offset: int) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if search:
            params["search"] = search
        payload = self.get(path, params)
        rows = payload.get("rows")
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ConnectorError(f"MoySklad API returned an unexpected {path} response")
        if not isinstance(payload.get("meta"), dict):
            raise ConnectorError(f"MoySklad API returned an unexpected {path} response")
        return payload
