"""Read-only YClients REST API v1 client: tokens from the environment only, redacted actionable errors."""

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

PARTNER_TOKEN_ENV = "YCLIENTS_PARTNER_TOKEN"
USER_TOKEN_ENV = "YCLIENTS_USER_TOKEN"
API_BASE_ENV = "YCLIENTS_API_BASE"
# The official docs at https://developers.yclients.com/ru/ list https://partner-api.yclients.ru as the API host.
DEFAULT_API_BASE = "https://partner-api.yclients.ru/api/v1"
ACCEPT = "application/vnd.yclients.v2+json"
DEFAULT_PAGE = 1
DEFAULT_COUNT = 20
MAX_COUNT = 100

_HINTS: dict[int, str] = {
    400: "check the request parameters",
    401: "check YCLIENTS_PARTNER_TOKEN and YCLIENTS_USER_TOKEN: the token is invalid or expired",
    403: "the token has no access to this company or lacks permission for this operation in YClients",
    404: "check the company id and YCLIENTS_API_BASE",
    422: "one or more request parameters are invalid: check the tool arguments",
    429: "YClients rate limit exceeded (200 requests per minute per IP); wait and retry later",
    500: "YClients service error; retry later",
    502: "YClients service error; retry later",
    503: "YClients service error; retry later",
    504: "YClients service error; retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _append_error(parts: list[str], error: Any) -> None:
    if isinstance(error, dict):
        text = str(error.get("message") or "").strip()
        code = error.get("code")
        if text and isinstance(code, int) and not isinstance(code, bool):
            parts.append(f"[{code}] {text}")
        elif text:
            parts.append(text)
    elif isinstance(error, str) and error.strip():
        parts.append(error.strip())


def _append_errors(parts: list[str], errors: Any) -> None:
    if isinstance(errors, list):
        for error in errors:
            _append_error(parts, error)
    elif isinstance(errors, dict):
        for values in errors.values():
            if isinstance(values, list):
                for value in values:
                    _append_error(parts, value)
            else:
                _append_error(parts, values)


def _describe_error(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    parts: list[str] = []
    meta = payload.get("meta")
    if isinstance(meta, dict):
        message = meta.get("message")
        if isinstance(message, str) and message.strip():
            parts.append(message.strip())
        _append_errors(parts, meta.get("errors"))
    _append_errors(parts, payload.get("errors"))
    if not parts:
        message = payload.get("message")
        if isinstance(message, str) and message.strip():
            parts.append(message.strip())
    return "; ".join(parts) or None


class YClientsClient:
    """YClients REST API v1 client; partner and user tokens never appear in results or error messages."""

    def __init__(
        self,
        *,
        partner_token: str,
        user_token: str | None = None,
        api_base: str = DEFAULT_API_BASE,
        http: httpx.Client | None = None,
    ) -> None:
        if not partner_token.strip():
            raise ConfigError(f"Environment variable {PARTNER_TOKEN_ENV} is not set")
        self._partner_token = partner_token.strip()
        user = (user_token or "").strip()
        self._api_base = api_base.strip().rstrip("/") or DEFAULT_API_BASE
        # Current docs use a single JWT; legacy tokens travel as "Bearer <partner_token>, User <user_token>".
        authorization = f"Bearer {self._partner_token}"
        if user:
            authorization = f"{authorization}, User {user}"
        self._authorization = authorization
        self._secrets = (self._partner_token, user, authorization.removeprefix("Bearer "))
        self._http = http or create_http_client()

    @classmethod
    def from_env(cls) -> YClientsClient:
        """Build a client from YCLIENTS_PARTNER_TOKEN, optional YCLIENTS_USER_TOKEN and optional YCLIENTS_API_BASE."""
        partner_token = require_env(
            PARTNER_TOKEN_ENV,
            hint="Issue an API token in YClients (Settings, API tokens) and set YCLIENTS_PARTNER_TOKEN to it.",
        )
        return cls(
            partner_token=partner_token,
            user_token=optional_env(USER_TOKEN_ENV, "") or None,
            api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE),
        )

    def close(self) -> None:
        self._http.close()

    def get(self, path: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Perform a GET request and return the JSON envelope; raise ConnectorError with a redacted message otherwise."""
        url = f"{self._api_base}{path}"
        query = {key: value for key, value in (params or {}).items() if value is not None}
        headers = {"Authorization": self._authorization, "Accept": ACCEPT, "Content-Type": "application/json"}
        try:
            response = self._http.get(url, params=query or None, headers=headers)
        except httpx.HTTPError as exc:
            raise network_error("YClients", path, exc, secrets=self._secrets, target=self._api_base) from None
        payload = _json_or_none(response)
        reason = response.reason_phrase or "no status text"
        if response.status_code >= 400:
            detail = _describe_error(payload)
            if detail is None:
                detail = (
                    f"unexpected non-JSON response ({reason})"
                    if payload is None
                    else f"request failed ({reason})"
                )
            raise api_error(
                "YClients",
                response.status_code,
                detail,
                secrets=self._secrets,
                hint=_HINTS.get(response.status_code),
            )
        if not isinstance(payload, dict):
            detail = (
                f"unexpected non-JSON response ({reason})"
                if payload is None
                else f"unexpected response without a JSON object ({reason})"
            )
            raise api_error("YClients", response.status_code, detail, secrets=self._secrets)
        if payload.get("success") is not True:
            detail = _describe_error(payload) or f"request failed ({reason})"
            raise api_error("YClients", response.status_code, detail, secrets=self._secrets)
        return payload

    def list_companies(
        self,
        *,
        city_id: int | None = None,
        page: int = DEFAULT_PAGE,
        count: int = DEFAULT_COUNT,
    ) -> dict[str, Any]:
        payload = self.get("/companies", {"city_id": city_id, "page": page, "count": count})
        return self._list("/companies", payload)

    def get_company(self, company_id: int) -> dict[str, Any]:
        path = f"/company/{company_id}/"
        payload = self.get(path)
        if not isinstance(payload.get("data"), dict):
            raise ConnectorError(f"YClients API returned an unexpected {path} response")
        return payload

    def list_staff(self, company_id: int) -> dict[str, Any]:
        path = f"/company/{company_id}/staff/"
        return self._list(path, self.get(path))

    def list_services(
        self,
        company_id: int,
        *,
        staff_id: int | None = None,
        category_id: int | None = None,
    ) -> dict[str, Any]:
        path = f"/company/{company_id}/services/"
        return self._list(path, self.get(path, {"staff_id": staff_id, "category_id": category_id}))

    def list_records(
        self,
        company_id: int,
        *,
        page: int = DEFAULT_PAGE,
        count: int = DEFAULT_COUNT,
        staff_id: int | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        path = f"/records/{company_id}"
        params = {
            "page": page,
            "count": count,
            "staff_id": staff_id,
            "start_date": start_date,
            "end_date": end_date,
        }
        return self._list(path, self.get(path, params))

    @staticmethod
    def _list(path: str, payload: dict[str, Any]) -> dict[str, Any]:
        data = payload.get("data")
        if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
            raise ConnectorError(f"YClients API returned an unexpected {path} response")
        return payload
