"""Shared runtime for Open_Ru_bot MCP connectors."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from typing import Any

import httpx
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

USER_AGENT = "Open_Ru_bot-MCP/1.0"
REDACTED = "***"
DEFAULT_CONNECT_TIMEOUT = 5.0
DEFAULT_READ_TIMEOUT = 30.0
DEFAULT_WRITE_TIMEOUT = 15.0
DEFAULT_POOL_TIMEOUT = 5.0


class ConnectorError(ToolError):
    """Actionable connector failure; the message is returned to the MCP client as a tool error."""


class ConfigError(ConnectorError):
    """Required connector configuration is missing or invalid."""


def require_env(name: str, *, hint: str | None = None) -> str:
    """Return a non-empty environment variable or raise ConfigError naming it, never its value."""
    value = os.environ.get(name, "").strip()
    if value:
        return value
    message = f"Environment variable {name} is not set"
    if hint:
        message = f"{message}. {hint}"
    raise ConfigError(message)


def optional_env(name: str, default: str) -> str:
    """Return a stripped environment variable or the default when it is missing or empty."""
    return os.environ.get(name, "").strip() or default


def redact(text: str, secrets: Iterable[str | None]) -> str:
    """Replace every occurrence of each secret in text with ***."""
    result = text
    for secret in sorted({secret for secret in secrets if secret}, key=len, reverse=True):
        result = result.replace(secret, REDACTED)
    return result


def default_timeout(read: float = DEFAULT_READ_TIMEOUT) -> httpx.Timeout:
    """Build the default httpx timeout: 5 s connect, 30 s read."""
    return httpx.Timeout(
        connect=DEFAULT_CONNECT_TIMEOUT,
        read=read,
        write=DEFAULT_WRITE_TIMEOUT,
        pool=DEFAULT_POOL_TIMEOUT,
    )


def create_http_client(
    *,
    timeout: httpx.Timeout | None = None,
    transport: httpx.BaseTransport | None = None,
) -> httpx.Client:
    """Create the shared httpx client: fixed timeouts, Open_Ru_bot User-Agent, no redirects."""
    # Connector tokens travel in request paths or query strings, so a redirect could forward them to another host.
    return httpx.Client(
        timeout=timeout or default_timeout(),
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        transport=transport,
        follow_redirects=False,
    )


def api_error(
    service: str,
    status: int,
    detail: str,
    *,
    secrets: Iterable[str | None] = (),
    hint: str | None = None,
) -> ConnectorError:
    """Build an actionable error for a failed API response, with secrets redacted."""
    message = f"{service} API error {status}: {detail}"
    if hint:
        message = f"{message} ({hint})"
    return ConnectorError(redact(message, secrets))


def network_error(
    service: str,
    operation: str,
    exc: httpx.HTTPError,
    *,
    secrets: Iterable[str | None] = (),
    target: str | None = None,
) -> ConnectorError:
    """Translate an httpx transport failure into an actionable error, with secrets redacted."""
    if isinstance(exc, httpx.TimeoutException):
        message = (
            f"{service} API request timed out while calling {operation} "
            "(the service did not respond in time; check network connectivity or retry later)"
        )
    elif isinstance(exc, httpx.ConnectError):
        where = f" at {target}" if target else ""
        message = (
            f"Could not connect to {service} API{where} while calling {operation} "
            "(check network connectivity, proxy settings and the API base URL)"
        )
    else:
        message = f"{service} API request failed while calling {operation}: {type(exc).__name__}: {exc}"
    return ConnectorError(redact(message, secrets))


def create_server(name: str, instructions: str) -> FastMCP:
    """Create a FastMCP server with the defaults shared by all connectors."""
    return FastMCP(name, instructions=instructions, mask_error_details=False)


def json_result(data: Any) -> str:
    """Serialize a tool result as compact JSON text without ASCII escaping."""
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))
