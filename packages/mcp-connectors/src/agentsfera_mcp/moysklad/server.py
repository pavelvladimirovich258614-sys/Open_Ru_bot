"""MoySklad JSON API 1.2 tools exposed by the AgentSfera MoySklad MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.moysklad.client import DEFAULT_LIST_LIMIT, MAX_LIST_LIMIT, MoySkladClient
from agentsfera_mcp.moysklad.format import (
    format_counterparties,
    format_employee,
    format_products,
    format_stock,
)
from agentsfera_mcp.runtime import create_server, json_result

SERVER_NAME = "agentsfera-moysklad"
INSTRUCTIONS = (
    "MoySklad JSON API 1.2 connector. MOYSKLAD_TOKEN is sent in the Authorization: Bearer header, and requests send "
    "Accept-Encoding: gzip, which MoySklad requires (a request without it fails with HTTP 415). "
    "List tools return one page of up to 100 records; total is meta.size, and next_offset is present when another page exists. "
    "moysklad_list_products reads product cards from /entity/product only: variants, bundles and services are not included. "
    "moysklad_get_stock reads total stock across all warehouses from /report/stock/all, not a per-warehouse breakdown. "
    "All tools are read-only and never create or change documents, so accounting data stays untouched."
)

ClientFactory = Callable[[], MoySkladClient]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the MoySklad MCP server; the client is created lazily so a missing token surfaces as a tool error."""
    cached: list[MoySkladClient] = []

    def get_client() -> MoySkladClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(MoySkladClient.from_env())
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
    def moysklad_whoami() -> str:
        """Check that MOYSKLAD_TOKEN is valid and return the employee bound to the token (GET /context/employee)."""
        return json_result(format_employee(get_client().whoami()))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def moysklad_list_products(
        search: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=255,
                description="Optional search text matched by MoySklad against product names, codes and articles.",
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of products to return, 1 to 100."),
        ] = DEFAULT_LIST_LIMIT,
        offset: Annotated[
            int,
            Field(ge=0, description="Number of matching products to skip; pass next_offset from the previous call to continue."),
        ] = 0,
    ) -> str:
        """Return MoySklad product cards (GET /entity/product) with id, name, code, article and archived flag."""
        return json_result(
            format_products(get_client().list_products(search=search, limit=limit, offset=offset))
        )

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def moysklad_get_stock(
        search: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=255,
                description="Optional search text matched by MoySklad against product names, codes and articles.",
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of stock rows to return, 1 to 100."),
        ] = DEFAULT_LIST_LIMIT,
        offset: Annotated[
            int,
            Field(ge=0, description="Number of matching rows to skip; pass next_offset from the previous call to continue."),
        ] = 0,
    ) -> str:
        """Return stock balances across all warehouses (GET /report/stock/all) with stock, reserve, in-transit quantity, stock days and unit of measure."""
        return json_result(format_stock(get_client().get_stock(search=search, limit=limit, offset=offset)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def moysklad_list_counterparties(
        search: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=255,
                description="Optional search text matched by MoySklad against counterparty names, codes and contacts.",
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of counterparties to return, 1 to 100."),
        ] = DEFAULT_LIST_LIMIT,
        offset: Annotated[
            int,
            Field(ge=0, description="Number of matching counterparties to skip; pass next_offset from the previous call to continue."),
        ] = 0,
    ) -> str:
        """Return MoySklad counterparties (GET /entity/counterparty) with id, name, code, company type, email, phone and INN."""
        return json_result(
            format_counterparties(
                get_client().list_counterparties(search=search, limit=limit, offset=offset)
            )
        )

    return mcp


mcp = build_server()
