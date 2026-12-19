"""Minimal Yandex Tracker API v3 client: token and organization ID from the environment only, redacted actionable errors."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import quote, urlsplit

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

TOKEN_ENV = "YANDEX_TRACKER_TOKEN"
ORG_ID_ENV = "YANDEX_TRACKER_ORG_ID"
ORG_HEADER_ENV = "YANDEX_TRACKER_ORG_HEADER"
AUTH_SCHEME_ENV = "YANDEX_TRACKER_AUTH_SCHEME"
API_BASE_ENV = "YANDEX_TRACKER_API_BASE"
DEFAULT_API_BASE = "https://api.tracker.yandex.net/v3"
DEFAULT_ORG_HEADER = "X-Org-ID"
CLOUD_ORG_HEADER = "X-Cloud-Org-ID"
DEFAULT_AUTH_SCHEME = "OAuth"
DEFAULT_LIST_LIMIT = 20
MAX_LIST_LIMIT = 50
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_ORG_HEADERS = {"x-org-id": "X-Org-ID", "x-cloud-org-id": "X-Cloud-Org-ID"}
_AUTH_SCHEMES = {"oauth": "OAuth", "bearer": "Bearer"}
_ISSUE_KEY_RE = re.compile(r"[A-Za-z0-9_-]{1,50}")

_HINTS: dict[int, str] = {
    400: "check the request parameters and the issue fields",
    401: "check YANDEX_TRACKER_TOKEN and YANDEX_TRACKER_ORG_ID: the token is invalid or expired, or the organization header does not match",
    403: "the user has no permission for this operation in Yandex Tracker",
    404: "check YANDEX_TRACKER_API_BASE, the resource path and the issue key",
    409: "the request conflicts with the current state of the issue",
    429: "Yandex Tracker limits request rate; wait and retry later",
    500: "Yandex Tracker service error; retry later",
    502: "Yandex Tracker service error; retry later",
    503: "Yandex Tracker service error; retry later",
    504: "Yandex Tracker service error; retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _normalize_api_base(value: str) -> str:
    raw = value.strip().rstrip("/")
    parts = urlsplit(raw)
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    valid = (
        bool(parts.netloc)
        and not parts.username
        and not parts.password
        and not parts.query
        and not parts.fragment
        and (scheme == "https" or (scheme == "http" and host in _LOOPBACK_HOSTS))
    )
    if not valid:
        raise ConfigError(
            f"{API_BASE_ENV} must be an https URL like {DEFAULT_API_BASE} "
            "(http is allowed only for loopback test servers)"
        )
    return raw


def _normalize_org_header(value: str) -> str:
    header = _ORG_HEADERS.get(value.strip().lower())
    if header is None:
        raise ConfigError(f"{ORG_HEADER_ENV} must be X-Org-ID or X-Cloud-Org-ID")
    return header


def _normalize_auth_scheme(value: str) -> str:
    scheme = _AUTH_SCHEMES.get(value.strip().lower())
    if scheme is None:
        raise ConfigError(f"{AUTH_SCHEME_ENV} must be OAuth or Bearer")
    return scheme


def _header_int(headers: httpx.Headers, name: str) -> int | None:
    value = headers.get(name)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _describe_error(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    parts: list[str] = []
    messages = payload.get("errorMessages")
    if isinstance(messages, list):
        parts = [str(message).strip() for message in messages if isinstance(message, str) and message.strip()]
    if not parts:
        errors = payload.get("errors")
        if isinstance(errors, str) and errors.strip():
            parts = [errors.strip()]
        elif isinstance(errors, list):
            parts = [str(error).strip() for error in errors if isinstance(error, str) and error.strip()]
        elif isinstance(errors, dict):
            parts = [
                f"{key}: {value}".strip()
                for key, value in errors.items()
                if isinstance(value, str) and value.strip()
            ]
    if not parts:
        message = payload.get("message")
        if isinstance(message, str) and message.strip():
            parts = [message.strip()]
    return "; ".join(parts) or None


class YandexTrackerClient:
    """Yandex Tracker API v3 client; the token never appears in results or error messages."""

    def __init__(
        self,
        *,
        token: str,
        org_id: str,
        api_base: str = DEFAULT_API_BASE,
        org_header: str = DEFAULT_ORG_HEADER,
        auth_scheme: str = DEFAULT_AUTH_SCHEME,
        http: httpx.Client | None = None,
    ) -> None:
        if not token.strip():
            raise ConfigError(f"Environment variable {TOKEN_ENV} is not set")
        if not org_id.strip():
            raise ConfigError(f"Environment variable {ORG_ID_ENV} is not set")
        self._token = token.strip()
        self._org_id = org_id.strip()
        self._api_base = _normalize_api_base(api_base)
        self._org_header = _normalize_org_header(org_header)
        self._auth_scheme = _normalize_auth_scheme(auth_scheme)
        self._http = http or create_http_client()

    @classmethod
    def from_env(cls) -> YandexTrackerClient:
        """Build a client from YANDEX_TRACKER_TOKEN, YANDEX_TRACKER_ORG_ID and optional overrides."""
        token = require_env(
            TOKEN_ENV,
            hint=(
                "Create an OAuth application at https://oauth.yandex.ru with the tracker:read or tracker:write scope "
                "and set YANDEX_TRACKER_TOKEN to its token."
            ),
        )
        org_id = require_env(
            ORG_ID_ENV,
            hint=(
                "Copy the organization ID from Administration -> Organizations (tracker.yandex.ru/admin/orgs) "
                "and set YANDEX_TRACKER_ORG_ID to it."
            ),
        )
        return cls(
            token=token,
            org_id=org_id,
            api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE),
            org_header=optional_env(ORG_HEADER_ENV, DEFAULT_ORG_HEADER),
            auth_scheme=optional_env(AUTH_SCHEME_ENV, DEFAULT_AUTH_SCHEME),
        )

    def close(self) -> None:
        self._http.close()

    def _headers(self) -> dict[str, str]:
        # Tracker accepts "OAuth <token>" for OAuth 2.0 tokens and "Bearer <token>" for Yandex Cloud IAM tokens.
        return {
            "Authorization": f"{self._auth_scheme} {self._token}",
            self._org_header: self._org_id,
        }

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_body: Mapping[str, Any] | None = None,
    ) -> tuple[Any, httpx.Headers]:
        url = f"{self._api_base}{path}"
        query = {key: value for key, value in (params or {}).items() if value is not None}
        try:
            response = self._http.request(
                method,
                url,
                params=query or None,
                json=dict(json_body) if json_body is not None else None,
                headers=self._headers(),
            )
        except httpx.HTTPError as exc:
            raise network_error("Yandex Tracker", path, exc, secrets=[self._token], target=self._api_base) from None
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
                "Yandex Tracker",
                response.status_code,
                detail,
                secrets=[self._token],
                hint=_HINTS.get(response.status_code),
            )
        if payload is None:
            raise api_error(
                "Yandex Tracker",
                response.status_code,
                f"unexpected non-JSON response ({reason})",
                secrets=[self._token],
            )
        return payload, response.headers

    def get_myself(self) -> dict[str, Any]:
        payload, _ = self._request("GET", "/myself")
        if not isinstance(payload, dict) or payload.get("uid") is None:
            raise ConnectorError("Yandex Tracker API returned an unexpected /myself response")
        return payload

    def search_issues(
        self,
        *,
        query: str | None = None,
        queue: str | None = None,
        status: str | None = None,
        assignee: str | None = None,
        page: int = 1,
        limit: int = DEFAULT_LIST_LIMIT,
    ) -> dict[str, Any]:
        query = query.strip() if query else None
        filters: dict[str, Any] = {
            key: value.strip()
            for key, value in (("queue", queue), ("status", status), ("assignee", assignee))
            if value and value.strip()
        }
        if query and filters:
            raise ConnectorError(
                "Pass either query or queue/status/assignee filter fields, not both: "
                "Yandex Tracker does not combine query with filter"
            )
        body: dict[str, Any] = {"query": query} if query else {"filter": filters}
        payload, headers = self._request(
            "POST",
            "/issues/_search",
            params={"perPage": limit, "page": page},
            json_body=body,
        )
        if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
            raise ConnectorError("Yandex Tracker API returned an unexpected /issues/_search response")
        return {
            "items": payload,
            "page": page,
            "total": _header_int(headers, "X-Total-Count"),
            "pages": _header_int(headers, "X-Total-Pages"),
        }

    def get_issue(self, issue_key: str) -> dict[str, Any]:
        key = issue_key.strip()
        if not _ISSUE_KEY_RE.fullmatch(key):
            raise ConnectorError("Yandex Tracker issue key may contain only letters, digits, underscores and hyphens")
        payload, _ = self._request("GET", f"/issues/{quote(key, safe='')}")
        if not isinstance(payload, dict) or not payload.get("key"):
            raise ConnectorError(f"Yandex Tracker API returned an unexpected issue response for {key}")
        return payload

    def create_issue(
        self,
        *,
        queue: str,
        summary: str,
        description: str | None = None,
        issue_type: str | None = None,
    ) -> dict[str, Any]:
        queue = queue.strip()
        summary = summary.strip()
        if not queue or not summary:
            raise ConnectorError("Yandex Tracker queue and summary must not be empty")
        body: dict[str, Any] = {"queue": queue, "summary": summary}
        if description and description.strip():
            body["description"] = description.strip()
        if issue_type and issue_type.strip():
            body["type"] = issue_type.strip()
        payload, _ = self._request("POST", "/issues", json_body=body)
        if isinstance(payload, list):
            payload = payload[0] if payload else None
        if not isinstance(payload, dict) or not payload.get("key"):
            raise ConnectorError("Yandex Tracker API returned an unexpected /issues response")
        return payload

    def list_queues(self, *, page: int = 1, limit: int = DEFAULT_LIST_LIMIT) -> dict[str, Any]:
        payload, headers = self._request("GET", "/queues", params={"perPage": limit, "page": page})
        if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
            raise ConnectorError("Yandex Tracker API returned an unexpected /queues response")
        return {
            "items": payload,
            "page": page,
            "total": _header_int(headers, "X-Total-Count"),
            "pages": _header_int(headers, "X-Total-Pages"),
        }
