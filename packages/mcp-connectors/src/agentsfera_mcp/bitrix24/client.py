"""Minimal Bitrix24 REST client over an inbound webhook: the webhook URL comes from the environment only."""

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

WEBHOOK_URL_ENV = "BITRIX24_WEBHOOK_URL"
WEBHOOK_URL_EXAMPLE = "https://portal.example/rest/USER_ID/WEBHOOK_CODE/"
DEFAULT_LIST_LIMIT = 10
MAX_LIST_LIMIT = 50
DEAL_LIST_SELECT = (
    "ID",
    "TITLE",
    "STAGE_ID",
    "CATEGORY_ID",
    "OPPORTUNITY",
    "CURRENCY_ID",
    "ASSIGNED_BY_ID",
    "DATE_CREATE",
)
TASK_LIST_SELECT = (
    "ID",
    "TITLE",
    "STATUS",
    "DEADLINE",
    "CREATED_DATE",
    "RESPONSIBLE_ID",
    "PRIORITY",
)

_CODE_HINTS: dict[str, str] = {
    "INVALID_CREDENTIALS": "check BITRIX24_WEBHOOK_URL: the webhook may have been deleted or regenerated",
    "NO_AUTH_FOUND": "check BITRIX24_WEBHOOK_URL: the request has no valid webhook credentials",
    "insufficient_scope": "recreate the webhook with the crm and task scopes required by this method",
    "expired_token": "check BITRIX24_WEBHOOK_URL: the credential has expired",
    "ACCESS_DENIED": "check the webhook user's access permissions and the portal plan",
    "ERROR_METHOD_NOT_FOUND": "the method is unavailable on this portal or the webhook lacks the required scope",
    "QUERY_LIMIT_EXCEEDED": "Bitrix24 request intensity limit exceeded; wait and retry later",
    "OPERATION_TIME_LIMIT": "the method is blocked for 5 minutes after the request resource limit was exceeded",
    "OVERLOAD_LIMIT": "REST API is blocked due to overload; contact Bitrix24 support",
    "PORTAL_DELETED": "the Bitrix24 portal is closed",
}

_STATUS_HINTS: dict[int, str] = {
    401: "check BITRIX24_WEBHOOK_URL",
    403: "check the webhook scope and the webhook user's access permissions",
    404: "check BITRIX24_WEBHOOK_URL and the webhook scope",
    429: "Bitrix24 limits request rate; wait and retry later",
    503: "Bitrix24 limits request rate; wait and retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _int_or_none(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _normalize_webhook_url(value: str) -> tuple[str, tuple[str, ...], str]:
    raw = value.strip()
    parts = urlsplit(raw)
    path = parts.path.rstrip("/")
    segments = [segment for segment in path.split("/") if segment]
    valid = (
        parts.scheme in {"http", "https"}
        and bool(parts.netloc)
        and not parts.query
        and not parts.fragment
        and "rest" in segments
        and len(segments) >= segments.index("rest") + 3
    )
    if not valid:
        raise ConfigError(f"{WEBHOOK_URL_ENV} must be an inbound webhook URL like {WEBHOOK_URL_EXAMPLE}")
    normalized = f"{parts.scheme}://{parts.netloc}/{path.lstrip('/')}"
    secret_code = segments[-1]
    candidates = [raw, normalized, f"{normalized}/"]
    if len(secret_code) >= 4:
        candidates.append(secret_code)
    secrets = tuple(dict.fromkeys(candidates))
    origin = f"{parts.scheme}://{parts.netloc}"
    return normalized, secrets, origin


class Bitrix24Client:
    """Bitrix24 REST client; the webhook URL never appears in results or error messages."""

    def __init__(self, *, webhook_url: str, http: httpx.Client | None = None) -> None:
        self._webhook_url, self._secrets, self._origin = _normalize_webhook_url(webhook_url)
        self._http = http or create_http_client()

    @classmethod
    def from_env(cls) -> Bitrix24Client:
        """Build a client from BITRIX24_WEBHOOK_URL, for example https://portal.example/rest/1/secret/."""
        webhook_url = require_env(
            WEBHOOK_URL_ENV,
            hint=(
                "Create an inbound webhook in Bitrix24 with the CRM and tasks scopes and set "
                f"{WEBHOOK_URL_ENV} to its URL, for example {WEBHOOK_URL_EXAMPLE}."
            ),
        )
        return cls(webhook_url=webhook_url)

    def close(self) -> None:
        self._http.close()

    def call(self, method: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Call a Bitrix24 REST method through the webhook and return the response envelope."""
        url = f"{self._webhook_url}/{method}.json"
        # The webhook URL embeds the secret code in its path, so every error below passes it through redact.
        try:
            response = self._http.post(url, json=dict(params or {}))
        except httpx.HTTPError as exc:
            raise network_error("Bitrix24", method, exc, secrets=self._secrets, target=self._origin) from None
        payload = _json_or_none(response)
        reason = response.reason_phrase or "no status text"
        if not isinstance(payload, dict):
            raise api_error(
                "Bitrix24",
                response.status_code,
                f"unexpected non-JSON response ({reason})",
                secrets=self._secrets,
                hint=_STATUS_HINTS.get(response.status_code),
            )
        error = payload.get("error")
        description = payload.get("error_description")
        if not _is_blank(error) or not _is_blank(description):
            code = "" if _is_blank(error) else str(error).strip()
            text = "" if _is_blank(description) else str(description).strip()
            detail = f"{code}: {text}" if code and text else code or text or str(response.reason_phrase or "request failed")
            raise api_error(
                "Bitrix24",
                response.status_code,
                detail,
                secrets=self._secrets,
                hint=_CODE_HINTS.get(code) or _STATUS_HINTS.get(response.status_code),
            )
        if "result" not in payload:
            raise api_error(
                "Bitrix24",
                response.status_code,
                f"unexpected response without result or error ({reason})",
                secrets=self._secrets,
                hint=_STATUS_HINTS.get(response.status_code),
            )
        return payload

    def get_profile(self) -> dict[str, Any]:
        result = self.call("profile").get("result")
        if isinstance(result, dict):
            if not result:
                raise ConnectorError("Bitrix24 returned an empty profile")
            return result
        if isinstance(result, list) and not result:
            raise ConnectorError("Bitrix24 profile is unavailable: the webhook user is inactive")
        raise ConnectorError("Bitrix24 API returned an unexpected profile result")

    def list_deals(self, *, stage_id: str | None = None, limit: int = DEFAULT_LIST_LIMIT) -> dict[str, Any]:
        params: dict[str, Any] = {
            "select": list(DEAL_LIST_SELECT),
            "order": {"DATE_CREATE": "DESC", "ID": "DESC"},
            "start": 0,
        }
        if stage_id:
            params["filter"] = {"STAGE_ID": stage_id}
        payload = self.call("crm.deal.list", params)
        items = self._expect_object_list("crm.deal.list", payload.get("result"))
        return {
            "items": items[:limit],
            "total": _int_or_none(payload.get("total")),
            "next": _int_or_none(payload.get("next")),
        }

    def get_deal(self, deal_id: int) -> dict[str, Any]:
        result = self.call("crm.deal.get", {"id": deal_id}).get("result")
        if isinstance(result, dict) and result:
            return result
        if result is None or (isinstance(result, (dict, list)) and not result):
            raise ConnectorError(f"Bitrix24 returned no deal with id {deal_id}")
        raise ConnectorError("Bitrix24 API returned an unexpected crm.deal.get result")

    def list_tasks(self, *, status: int | None = None, limit: int = DEFAULT_LIST_LIMIT) -> dict[str, Any]:
        params: dict[str, Any] = {
            "select": list(TASK_LIST_SELECT),
            "order": {"ID": "desc"},
            "start": 0,
        }
        if status is not None:
            params["filter"] = {"REAL_STATUS": status}
        payload = self.call("tasks.task.list", params)
        result = payload.get("result")
        if not isinstance(result, dict) or not isinstance(result.get("tasks"), list):
            raise ConnectorError("Bitrix24 API returned an unexpected tasks.task.list result")
        items = self._expect_object_list("tasks.task.list", result["tasks"])
        total = _int_or_none(payload.get("total"))
        if total is None:
            total = _int_or_none(result.get("total"))
        return {"items": items[:limit], "total": total, "next": _int_or_none(payload.get("next"))}

    def create_lead(
        self,
        *,
        title: str,
        name: str | None = None,
        phone: str | None = None,
        comment: str | None = None,
    ) -> int:
        fields: dict[str, Any] = {"TITLE": title}
        if name:
            fields["NAME"] = name
        if phone:
            fields["PHONE"] = [{"VALUE": phone, "VALUE_TYPE": "WORK"}]
        if comment:
            fields["COMMENTS"] = comment
        result = self.call("crm.lead.add", {"fields": fields}).get("result")
        if isinstance(result, int) and not isinstance(result, bool):
            return result
        if isinstance(result, str) and result.strip().isdigit():
            return int(result.strip())
        raise ConnectorError("Bitrix24 API returned an unexpected crm.lead.add result")

    def _expect_object_list(self, method: str, value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
            raise ConnectorError(f"Bitrix24 API returned an unexpected {method} result")
        return value
