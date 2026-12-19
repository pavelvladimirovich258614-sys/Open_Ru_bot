"""YClients REST API v1 tools exposed by the AgentSfera YClients MCP server."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.runtime import create_server, json_result
from agentsfera_mcp.yclients.client import (
    DEFAULT_COUNT,
    DEFAULT_PAGE,
    MAX_COUNT,
    YClientsClient,
)
from agentsfera_mcp.yclients.format import (
    format_companies,
    format_company,
    format_records,
    format_services,
    format_staff_list,
)

SERVER_NAME = "agentsfera-yclients"
INSTRUCTIONS = (
    "YClients REST API v1 read-only connector for salons and studios. YCLIENTS_PARTNER_TOKEN is sent in the "
    "Authorization header; current YClients docs use a single JWT (Bearer token), and when the legacy "
    "YCLIENTS_USER_TOKEN is also set the legacy header Bearer partner_token, User user_token is sent. "
    "Requests send Accept: application/vnd.yclients.v2+json. "
    "yclients_list_companies calls GET /companies with optional city_id, page and count; yclients_get_company "
    "reads one company; yclients_list_staff returns the staff of a company; yclients_list_services returns the "
    "services of a company with optional staff_id and category_id filters; yclients_list_records returns "
    "appointment records of a company page by page with optional staff_id and session date filters "
    "(start_date/end_date, YYYY-MM-DD). Count is 1 to 100 per page (default 20), page starts at 1. "
    "All tools only read data and never create or change companies, staff, services or records."
)

ClientFactory = Callable[[], YClientsClient]

READ_ONLY = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=True,
)

CompanyId = Annotated[int, Field(ge=1, description="YClients company (branch) id.")]
Page = Annotated[int, Field(ge=1, description="Page number starting from 1.")]
Count = Annotated[int, Field(ge=1, le=MAX_COUNT, description="Number of items per page, 1 to 100.")]
StaffIdFilter = Annotated[int | None, Field(ge=1, description="Optional YClients staff id filter.")]
SessionDate = Annotated[
    date | None,
    Field(description="Optional session date filter in YYYY-MM-DD format."),
]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the YClients MCP server; the client is created lazily so missing tokens surface as a tool error."""
    cached: list[YClientsClient] = []

    def get_client() -> YClientsClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(YClientsClient.from_env())
        return cached[0]

    mcp = create_server(SERVER_NAME, INSTRUCTIONS)

    @mcp.tool(annotations=READ_ONLY)
    def yclients_list_companies(
        city_id: Annotated[
            int | None,
            Field(ge=1, description="Optional YClients city id filter (GET /companies?city_id=...)."),
        ] = None,
        page: Page = DEFAULT_PAGE,
        count: Count = DEFAULT_COUNT,
    ) -> str:
        """Return YClients companies (GET /companies) page by page with id, title, city, address, phone and active flag."""
        return json_result(
            format_companies(get_client().list_companies(city_id=city_id, page=page, count=count))
        )

    @mcp.tool(annotations=READ_ONLY)
    def yclients_get_company(company_id: CompanyId) -> str:
        """Return one YClients company (GET /company/{company_id}/) with title, city, address, phone, site and active flag."""
        return json_result(format_company(get_client().get_company(company_id)["data"]))

    @mcp.tool(annotations=READ_ONLY)
    def yclients_list_staff(company_id: CompanyId) -> str:
        """Return the staff of a YClients company (GET /company/{company_id}/staff/) with id, name, specialization, position and online/bookable flags."""
        return json_result(format_staff_list(get_client().list_staff(company_id)))

    @mcp.tool(annotations=READ_ONLY)
    def yclients_list_services(
        company_id: CompanyId,
        staff_id: Annotated[
            int | None,
            Field(ge=1, description="Optional staff id filter: only services provided by this staff member."),
        ] = None,
        category_id: Annotated[
            int | None,
            Field(ge=1, description="Optional service category id filter."),
        ] = None,
    ) -> str:
        """Return the services of a YClients company (GET /company/{company_id}/services/) with id, title, category, price range, duration and active flag."""
        return json_result(
            format_services(
                get_client().list_services(company_id, staff_id=staff_id, category_id=category_id)
            )
        )

    @mcp.tool(annotations=READ_ONLY)
    def yclients_list_records(
        company_id: CompanyId,
        page: Page = DEFAULT_PAGE,
        count: Count = DEFAULT_COUNT,
        staff_id: StaffIdFilter = None,
        start_date: SessionDate = None,
        end_date: SessionDate = None,
    ) -> str:
        """Return appointment records of a YClients company (GET /records/{company_id}) page by page with optional staff_id and session date range start_date..end_date."""
        return json_result(
            format_records(
                get_client().list_records(
                    company_id,
                    page=page,
                    count=count,
                    staff_id=staff_id,
                    start_date=start_date.isoformat() if start_date is not None else None,
                    end_date=end_date.isoformat() if end_date is not None else None,
                )
            )
        )

    return mcp


mcp = build_server()
