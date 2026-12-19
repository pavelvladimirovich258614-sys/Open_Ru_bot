"""amoCRM API v4 read-only tools exposed by the AgentSfera amoCRM MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.amocrm.client import DEFAULT_LIST_LIMIT, MAX_LIST_LIMIT, AmoCRMClient
from agentsfera_mcp.amocrm.format import (
    format_account,
    format_contact_list,
    format_lead,
    format_lead_list,
    format_pipelines,
)
from agentsfera_mcp.runtime import create_server, json_result

SERVER_NAME = "agentsfera-amocrm"
INSTRUCTIONS = (
    "amoCRM API v4 read-only connector. AMOCRM_BASE_URL is the portal origin like https://example.amocrm.ru; "
    "AMOCRM_ACCESS_TOKEN is a long-lived access token from an amoCRM integration, sent as Authorization: Bearer. "
    "Both values come from environment variables and the token is never returned or included in errors. "
    "List tools use the documented page and limit query parameters (amoCRM accepts up to 250 per page; "
    "this connector caps limit at 50) and an optional query search text. "
    "An empty result page is normal: amoCRM answers 204 No Content when nothing matches. "
    "All tools only read account data and never create or change records."
)

ClientFactory = Callable[[], AmoCRMClient]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the amoCRM MCP server; the client is created lazily so a missing token surfaces as a tool error."""
    cached: list[AmoCRMClient] = []

    def get_client() -> AmoCRMClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(AmoCRMClient.from_env())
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
    def amocrm_get_account() -> str:
        """Check that AMOCRM_BASE_URL and AMOCRM_ACCESS_TOKEN are valid and return account details: id, name, subdomain, current user and enabled features (GET /api/v4/account)."""
        return json_result(format_account(get_client().get_account()))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def amocrm_list_leads(
        search: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=255,
                description="Optional search text (amoCRM query parameter) matched by amoCRM against filled lead fields.",
            ),
        ] = None,
        page: Annotated[
            int,
            Field(ge=1, description="Result page number starting from 1; pass the next page to continue."),
        ] = 1,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of leads to return, 1 to 50."),
        ] = DEFAULT_LIST_LIMIT,
    ) -> str:
        """Return one page of amoCRM leads (GET /api/v4/leads) with id, name, price, pipeline, status, responsible user, tags and timestamps; has_more shows whether another page exists."""
        return json_result(
            format_lead_list(get_client().list_leads(search=search, page=page, limit=limit))
        )

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def amocrm_get_lead(
        lead_id: Annotated[
            int,
            Field(ge=1, description="amoCRM lead ID, for example 19619."),
        ],
    ) -> str:
        """Return one amoCRM lead by ID (GET /api/v4/leads/{id}) with title, price, pipeline, status, responsible user, tags and timestamps."""
        return json_result(format_lead(get_client().get_lead(lead_id)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def amocrm_list_pipelines() -> str:
        """Return all amoCRM sales pipelines (GET /api/v4/leads/pipelines) with id, name, main and archive flags and their statuses."""
        return json_result(format_pipelines(get_client().list_pipelines()))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def amocrm_list_contacts(
        search: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=255,
                description="Optional search text (amoCRM query parameter) matched by amoCRM against filled contact fields.",
            ),
        ] = None,
        page: Annotated[
            int,
            Field(ge=1, description="Result page number starting from 1; pass the next page to continue."),
        ] = 1,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of contacts to return, 1 to 50."),
        ] = DEFAULT_LIST_LIMIT,
    ) -> str:
        """Return one page of amoCRM contacts (GET /api/v4/contacts) with id, name, responsible user and company id; has_more shows whether another page exists."""
        return json_result(
            format_contact_list(get_client().list_contacts(search=search, page=page, limit=limit))
        )

    return mcp


mcp = build_server()
