"""Skeleton API client: copy together with the rest of the template package."""

from __future__ import annotations

from typing import Any

import httpx

from agentsfera_mcp.runtime import (
    ConfigError,
    api_error,
    create_http_client,
    network_error,
    optional_env,
    require_env,
)

TOKEN_ENV = "EXAMPLE_API_TOKEN"
API_BASE_ENV = "EXAMPLE_API_BASE"
DEFAULT_API_BASE = "https://api.example.invalid"

_HINTS: dict[int, str] = {
    401: "check EXAMPLE_API_TOKEN",
    403: "the token has no access to this resource",
    404: "check the resource id and EXAMPLE_API_BASE",
    429: "the service rate limit is exceeded; wait and retry later",
}


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _describe_error(payload: Any, response: httpx.Response, fallback: str) -> str:
    if isinstance(payload, dict):
        message = payload.get("message") or payload.get("error")
        if message:
            return str(message)
    return response.reason_phrase or fallback


class ExampleClient:
    """Example service client: token from the environment only, errors redacted and actionable."""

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
    def from_env(cls) -> ExampleClient:
        token = require_env(
            TOKEN_ENV,
            hint="Create an API token in the service dashboard and set EXAMPLE_API_TOKEN to it.",
        )
        return cls(token=token, api_base=optional_env(API_BASE_ENV, DEFAULT_API_BASE))

    def close(self) -> None:
        self._http.close()

    def _request(self, http_method: str, path: str, *, json_body: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self._api_base}/{path.lstrip('/')}"
        operation = f"{http_method} {path}"
        try:
            response = self._http.request(
                http_method,
                url,
                json=json_body,
                headers={"Authorization": f"Bearer {self._token}"},
            )
        except httpx.HTTPError as exc:
            raise network_error("Example", operation, exc, secrets=[self._token], target=self._api_base) from None
        payload = _json_or_none(response)
        if response.status_code >= 400:
            detail = _describe_error(payload, response, "request failed")
            raise api_error(
                "Example",
                response.status_code,
                detail,
                secrets=[self._token],
                hint=_HINTS.get(response.status_code),
            )
        if not isinstance(payload, dict):
            raise api_error(
                "Example",
                response.status_code,
                "unexpected non-JSON response",
                secrets=[self._token],
            )
        return payload

    def ping(self) -> dict[str, Any]:
        payload = self._request("GET", "/ping")
        return {"status": str(payload.get("status", "unknown"))}

    def create_note(self, text: str) -> dict[str, Any]:
        note = self._request("POST", "/notes", json_body={"text": text})
        return {"id": note.get("id"), "text": note.get("text", text)}
