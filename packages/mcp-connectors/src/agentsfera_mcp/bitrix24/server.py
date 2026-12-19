"""Bitrix24 REST tools exposed by the AgentSfera Bitrix24 MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.bitrix24.client import DEFAULT_LIST_LIMIT, MAX_LIST_LIMIT, Bitrix24Client
from agentsfera_mcp.bitrix24.format import (
    format_deal,
    format_deal_list,
    format_lead,
    format_profile,
    format_task_list,
)
from agentsfera_mcp.runtime import create_server, json_result

SERVER_NAME = "agentsfera-bitrix24"
INSTRUCTIONS = (
    "Bitrix24 REST connector for an inbound webhook. BITRIX24_WEBHOOK_URL contains the portal, user ID and secret code; "
    "it is never returned or included in errors. "
    "Tools call the documented webhook REST methods profile, crm.deal.list, crm.deal.get, tasks.task.list and crm.lead.add "
    "with the .json suffix, so the webhook needs the crm and task scopes. "
    "Bitrix24 documents REST 3.0 versions of the CRM methods under /rest/api/; both versions work simultaneously. "
    "List limits truncate the first page of 50 records that Bitrix24 returns; total and has_more show whether more records match. "
    "Read-only tools do not change Bitrix24 state; bitrix24_create_lead adds a lead to CRM."
)

ClientFactory = Callable[[], Bitrix24Client]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the Bitrix24 MCP server; the client is created lazily so a missing webhook surfaces as a tool error."""
    cached: list[Bitrix24Client] = []

    def get_client() -> Bitrix24Client:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(Bitrix24Client.from_env())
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
    def bitrix24_get_profile() -> str:
        """Check that BITRIX24_WEBHOOK_URL is valid and return the webhook user's profile: id, admin flag, name, last name and time zone."""
        return json_result(format_profile(get_client().get_profile()))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def bitrix24_list_deals(
        stage_id: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=50,
                description="Deal stage ID to filter by, for example C1:NEW or NEW. Omit to list deals from all stages.",
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of deals to return, 1 to 50."),
        ] = DEFAULT_LIST_LIMIT,
    ) -> str:
        """Return the newest Bitrix24 deals (first page of up to 50) with id, title, stage, pipeline, amount, currency and responsible user."""
        return json_result(format_deal_list(get_client().list_deals(stage_id=stage_id, limit=limit)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def bitrix24_get_deal(
        deal_id: Annotated[
            int,
            Field(ge=1, description="Bitrix24 deal ID, for example 410."),
        ],
    ) -> str:
        """Return one Bitrix24 deal by ID with title, stage, amount, company, contact, source, dates and comments."""
        return json_result(format_deal(get_client().get_deal(deal_id)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def bitrix24_list_tasks(
        status: Annotated[
            int | None,
            Field(
                ge=2,
                le=6,
                description=(
                    "Task status to filter by: 2 waiting for execution, 3 in progress, 4 awaiting control, "
                    "5 completed, 6 deferred. Omit to list tasks with any status."
                ),
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of tasks to return, 1 to 50."),
        ] = DEFAULT_LIST_LIMIT,
    ) -> str:
        """Return Bitrix24 tasks visible to the webhook user (first page of up to 50) with id, title, status, deadline, creation date, responsible user and priority."""
        return json_result(format_task_list(get_client().list_tasks(status=status, limit=limit)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
    )
    def bitrix24_create_lead(
        title: Annotated[
            str,
            Field(min_length=1, max_length=255, description="Lead title, 1 to 255 characters."),
        ],
        name: Annotated[
            str | None,
            Field(min_length=1, max_length=50, description="Contact first name, up to 50 characters."),
        ] = None,
        phone: Annotated[
            str | None,
            Field(min_length=1, max_length=250, description="Contact phone number, up to 250 characters; stored as a WORK phone."),
        ] = None,
        comment: Annotated[
            str | None,
            Field(min_length=1, max_length=4000, description="Comment for the lead, up to 4000 characters."),
        ] = None,
    ) -> str:
        """Create a new lead in Bitrix24 CRM and return its numeric ID. The new lead appears in the portal immediately."""
        lead_id = get_client().create_lead(title=title, name=name, phone=phone, comment=comment)
        return json_result(format_lead(lead_id))

    return mcp


mcp = build_server()
