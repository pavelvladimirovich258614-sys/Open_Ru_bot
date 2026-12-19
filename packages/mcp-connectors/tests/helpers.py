"""Shared helpers for tests that drive FastMCP servers in memory."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any

from fastmcp import Client, FastMCP

TESTS_DIR = Path(__file__).resolve().parent
PACKAGE_DIR = TESTS_DIR.parent
SRC_DIR = PACKAGE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def call_tool(server: FastMCP, name: str, arguments: dict[str, Any] | None = None) -> tuple[bool, str]:
    """Call a tool through the MCP client and return (is_error, text)."""

    async def run() -> tuple[bool, str]:
        async with Client(server) as client:
            result = await client.call_tool(name, arguments or {}, raise_on_error=False)
            text = result.content[0].text if result.content else ""
            return bool(result.is_error), text

    return asyncio.run(run())


def list_tools(server: FastMCP) -> list[Any]:
    """List the tools exposed by a server through the MCP client."""

    async def run() -> list[Any]:
        async with Client(server) as client:
            return list(await client.list_tools())

    return asyncio.run(run())
