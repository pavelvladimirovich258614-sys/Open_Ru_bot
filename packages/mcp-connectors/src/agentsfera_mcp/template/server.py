"""Skeleton MCP server: replace Example with your service and keep the runtime conventions."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.runtime import create_server, json_result
from agentsfera_mcp.template.client import ExampleClient

SERVER_NAME = "agentsfera-example"
INSTRUCTIONS = (
    "Example connector that shows the AgentSfera MCP conventions: "
    "an agentsfera-<service> server name, a <service>_ prefix on every tool, "
    "Pydantic-typed arguments, explicit readOnly/destructive/openWorld annotations, "
    "a client created lazily from environment variables and actionable errors without secrets."
)

ClientFactory = Callable[[], ExampleClient]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the example MCP server; the client is created on the first tool call."""
    cached: list[ExampleClient] = []

    def get_client() -> ExampleClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(ExampleClient.from_env())
        return cached[0]

    mcp = create_server(SERVER_NAME, INSTRUCTIONS)

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def example_ping() -> str:
        """Check that EXAMPLE_API_TOKEN is valid and the service is reachable."""
        return json_result(get_client().ping())

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
    )
    def example_create_note(
        text: Annotated[str, Field(min_length=1, max_length=2000, description="Note text, 1 to 2000 characters.")],
    ) -> str:
        """Create a note in the example service and return its id and text."""
        return json_result(get_client().create_note(text))

    return mcp


mcp = build_server()
