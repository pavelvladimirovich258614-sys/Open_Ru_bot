"""Minimal Yandex Metrica API client: OAuth token from the environment only, redacted actionable errors."""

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

TOKEN_ENV = "YANDEX_METRICA_TOKEN"
API_BASE_ENV = "YANDEX_METRICA_API_BASE"
DEFAULT_API_BASE = "https://api-metrika.yandex.net"
DEFAULT_LIST_LIMIT = 20
MAX_LIST_LIMIT = 100
DEFAULT_DATE1 = "6daysAgo"
DEFAULT_DATE2 = "today"
COUNTERS_PATH = "/management/v1/counters"
STATS_PATH = "/stat/v1/data"
ATTRIBUTE_PATTERN = r"ym:[a-z]+:[A-Za-z0-9_]+"
METRICS_PATTERN = rf"^{ATTRIBUTE_PATTERN}(?:,{ATTRIBUTE_PATTERN}){{0,19}}$"
DIMENSIONS_PATTERN = rf"^{ATTRIBUTE_PATTERN}(?:,{ATTRIBUTE_PATTERN}){{0,9}}$"
DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$|^today$|^yesterday$|^\d+daysAgo$"

_HINTS: dict[int, str] = {
    400: "check the query parameters: counter_id, metrics, dimensions, date1, date2, limit and filters",
    401: "check YANDEX_METRICA_TOKEN: the OAuth token is missing, expired or invalid",
    403: "the token has no access to this counter or the OAuth app lacks the metrika:read scope",
    404: "check counter_id and YANDEX_METRICA_API_BASE: the counter or goal was not found",
    406: "the requested response format is not supported",
    409: "the request conflicts with the current state of the counter",
    429: "Yandex Metrica API quota exceeded; wait and retry later",
    500: "Yandex Metrica service error; retry later",
    502: "Yandex Metrica service error; retry later",
    503: "Yandex Metrica service error; retry later",
    504: "Yandex Metrica service error; retry later",
}


def counter_path(counter_id: int) -> str:
    """Management API path of one counter."""
    return f"/management/v1/counter/{counter_id}"


def goals_path(counter_id: int) -> str:
    """Management API path of a counter's goal list."""
    return f"/management/v1/counter/{counter_id}/goals"


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _describe_errors(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    errors = payload.get("errors")
    parts: list[str] = []
    if isinstance(errors, list):
        for error in errors:
            if not isinstance(error, dict):
                continue
            message = str(error.get("message") or "").strip()
            error_type = str(error.get("error_type") or "").strip()
            if error_type and message:
                parts.append(f"[{error_type}] {message}")
            elif message:
                parts.append(message)
            elif error_type:
                parts.append(f"[{error_type}]")
    if parts:
        return "; ".join(parts)
    message = payload.get("message")
    if isinstance(message, str) and message.strip():
        return message.strip()
    return None


class YandexMetricaClient:
    """Yandex Metrica API client; the OAuth token never appears in results or error messages."""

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
    def from_env(cls) -> YandexMetricaClient:
        """Build a client from YANDEX_METRICA_TOKEN and optional YANDEX_METRICA_API_BASE."""
        token = require_env(
            TOKEN_ENV,
            hint="Create an OAuth app with the metrika:read scope and set YANDEX_METRICA_TOKEN to the issued token.",
        )
        return cls(token=token, api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE))

    def close(self) -> None:
        self._http.close()

    def get(self, path: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Perform a GET request and return the JSON object; raise ConnectorError with a redacted message otherwise."""
        url = f"{self._api_base}{path}"
        query = {key: value for key, value in (params or {}).items() if value is not None}
        # Yandex Metrica API expects the OAuth scheme (Authorization: OAuth <token>); the token never goes into the URL.
        headers = {"Authorization": f"OAuth {self._token}"}
        try:
            response = self._http.get(url, params=query or None, headers=headers)
        except httpx.HTTPError as exc:
            raise network_error("Yandex Metrica", path, exc, secrets=[self._token], target=self._api_base) from None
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
                "Yandex Metrica",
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
            raise api_error("Yandex Metrica", response.status_code, detail, secrets=[self._token])
        return payload

    def get_counter(self, counter_id: int) -> dict[str, Any]:
        path = counter_path(counter_id)
        payload = self.get(path)
        if not isinstance(payload.get("counter"), dict):
            raise ConnectorError(f"Yandex Metrica API returned an unexpected {path} response")
        return payload

    def list_goals(self, counter_id: int) -> dict[str, Any]:
        path = goals_path(counter_id)
        payload = self.get(path)
        goals = payload.get("goals")
        if not isinstance(goals, list) or not all(isinstance(goal, dict) for goal in goals):
            raise ConnectorError(f"Yandex Metrica API returned an unexpected {path} response")
        return payload

    def list_counters(
        self,
        *,
        search: str | None = None,
        limit: int = DEFAULT_LIST_LIMIT,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"per_page": limit}
        if search:
            params["search_string"] = search
        payload = self.get(COUNTERS_PATH, params)
        counters = payload.get("counters")
        if not isinstance(counters, list) or not all(isinstance(counter, dict) for counter in counters):
            raise ConnectorError(f"Yandex Metrica API returned an unexpected {COUNTERS_PATH} response")
        return payload

    def get_stats(
        self,
        *,
        counter_id: int,
        metrics: str,
        date1: str = DEFAULT_DATE1,
        date2: str = DEFAULT_DATE2,
        dimensions: str | None = None,
        limit: int = DEFAULT_LIST_LIMIT,
        filters: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "ids": counter_id,
            "metrics": metrics,
            "date1": date1,
            "date2": date2,
            "limit": limit,
        }
        if dimensions:
            params["dimensions"] = dimensions
        if filters:
            params["filters"] = filters
        payload = self.get(STATS_PATH, params)
        rows = payload.get("data")
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ConnectorError(f"Yandex Metrica API returned an unexpected {STATS_PATH} response")
        for row in rows:
            if not isinstance(row.get("dimensions", []), list) or not isinstance(row.get("metrics", []), list):
                raise ConnectorError(f"Yandex Metrica API returned an unexpected {STATS_PATH} response")
        return payload
