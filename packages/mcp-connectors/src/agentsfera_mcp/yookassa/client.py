"""Read-only YooKassa API v3 client: shop credentials from the environment only, redacted actionable errors."""

from __future__ import annotations

import base64
import re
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

SHOP_ID_ENV = "YOOKASSA_SHOP_ID"
SECRET_KEY_ENV = "YOOKASSA_SECRET_KEY"
API_BASE_ENV = "YOOKASSA_API_BASE"
DEFAULT_API_BASE = "https://api.yookassa.ru/v3"
DEFAULT_LIST_LIMIT = 10
MAX_LIST_LIMIT = 100

_OBJECT_ID = re.compile(r"^[0-9A-Za-z-]{36}$")

_HINTS: dict[int, str] = {
    400: "check the request parameters",
    401: "check YOOKASSA_SHOP_ID and YOOKASSA_SECRET_KEY: the shop ID or secret key is invalid",
    403: "the secret key lacks permission for this operation in YooKassa",
    404: "check the object id and YOOKASSA_API_BASE: the object was not found in this shop",
    429: "YooKassa rate limit exceeded; wait and retry later",
    500: "YooKassa service error; retry later",
    502: "YooKassa service error; retry later",
    503: "YooKassa service error; retry later",
    504: "YooKassa service error; retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _describe_error(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    code = payload.get("code")
    code_text = code.strip() if isinstance(code, str) and code.strip() else None
    if code_text is None and payload.get("type") != "error":
        return None
    description = payload.get("description")
    parameter = payload.get("parameter")
    description_text = description.strip() if isinstance(description, str) and description.strip() else None
    if code_text and description_text:
        detail: str | None = f"{code_text}: {description_text}"
    else:
        detail = description_text or code_text
    if detail and isinstance(parameter, str) and parameter.strip():
        detail = f"{detail} (parameter: {parameter.strip()})"
    return detail


def _object_id(value: str, label: str) -> str:
    candidate = value.strip()
    if not _OBJECT_ID.fullmatch(candidate):
        raise ConnectorError(f"{label} must be a 36-character YooKassa object id")
    return candidate


class YooKassaClient:
    """YooKassa API v3 client; the shop ID, secret key and encoded Basic credential never appear in results or errors."""

    def __init__(
        self,
        *,
        shop_id: str,
        secret_key: str,
        api_base: str = DEFAULT_API_BASE,
        http: httpx.Client | None = None,
    ) -> None:
        if not shop_id.strip():
            raise ConfigError(f"Environment variable {SHOP_ID_ENV} is not set")
        if not secret_key.strip():
            raise ConfigError(f"Environment variable {SECRET_KEY_ENV} is not set")
        self._shop_id = shop_id.strip()
        self._secret_key = secret_key.strip()
        self._api_base = api_base.strip().rstrip("/") or DEFAULT_API_BASE
        encoded = base64.b64encode(f"{self._shop_id}:{self._secret_key}".encode()).decode("ascii")
        self._authorization = f"Basic {encoded}"
        self._secrets = (self._shop_id, self._secret_key, encoded)
        self._http = http or create_http_client()

    @classmethod
    def from_env(cls) -> YooKassaClient:
        """Build a client from YOOKASSA_SHOP_ID, YOOKASSA_SECRET_KEY and optional YOOKASSA_API_BASE."""
        shop_id = require_env(
            SHOP_ID_ENV,
            hint="Copy the shop ID (shopId) from the YooKassa merchant profile and set YOOKASSA_SHOP_ID to it.",
        )
        secret_key = require_env(
            SECRET_KEY_ENV,
            hint="Issue a secret key in YooKassa (Integrations, API keys) and set YOOKASSA_SECRET_KEY to it.",
        )
        return cls(
            shop_id=shop_id,
            secret_key=secret_key,
            api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE),
        )

    def close(self) -> None:
        self._http.close()

    def get(self, path: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Perform a GET request and return the JSON object; raise ConnectorError with a redacted message otherwise."""
        url = f"{self._api_base}{path}"
        query = {key: value for key, value in (params or {}).items() if value is not None}
        try:
            response = self._http.get(url, params=query or None, headers={"Authorization": self._authorization})
        except httpx.HTTPError as exc:
            raise network_error("YooKassa", path, exc, secrets=self._secrets, target=self._api_base) from None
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
                "YooKassa",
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
            raise api_error("YooKassa", response.status_code, detail, secrets=self._secrets)
        return payload

    def get_payment(self, payment_id: str) -> dict[str, Any]:
        path = f"/payments/{_object_id(payment_id, 'payment_id')}"
        return self._single(path, self.get(path))

    def list_payments(
        self,
        *,
        status: str | None = None,
        limit: int = DEFAULT_LIST_LIMIT,
        cursor: str | None = None,
        created_at_gte: str | None = None,
        created_at_lte: str | None = None,
    ) -> dict[str, Any]:
        params = {
            "status": status,
            "limit": limit,
            "cursor": cursor,
            "created_at.gte": created_at_gte,
            "created_at.lte": created_at_lte,
        }
        return self._list("/payments", self.get("/payments", params))

    def get_refund(self, refund_id: str) -> dict[str, Any]:
        path = f"/refunds/{_object_id(refund_id, 'refund_id')}"
        return self._single(path, self.get(path))

    def list_refunds(
        self,
        *,
        status: str | None = None,
        payment_id: str | None = None,
        limit: int = DEFAULT_LIST_LIMIT,
        cursor: str | None = None,
        created_at_gte: str | None = None,
        created_at_lte: str | None = None,
    ) -> dict[str, Any]:
        payment_filter = _object_id(payment_id, "payment_id") if payment_id is not None else None
        params = {
            "status": status,
            "payment_id": payment_filter,
            "limit": limit,
            "cursor": cursor,
            "created_at.gte": created_at_gte,
            "created_at.lte": created_at_lte,
        }
        return self._list("/refunds", self.get("/refunds", params))

    @staticmethod
    def _single(path: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not payload.get("id"):
            raise ConnectorError(f"YooKassa API returned an unexpected {path} response")
        return payload

    @staticmethod
    def _list(path: str, payload: dict[str, Any]) -> dict[str, Any]:
        items = payload.get("items")
        if (
            payload.get("type") != "list"
            or not isinstance(items, list)
            or not all(isinstance(item, dict) for item in items)
        ):
            raise ConnectorError(f"YooKassa API returned an unexpected {path} response")
        return payload
