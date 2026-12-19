"""Yandex Metrica API tools exposed by the AgentSfera Yandex Metrica MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.runtime import create_server, json_result
from agentsfera_mcp.yandex_metrica.client import (
    DATE_PATTERN,
    DEFAULT_DATE1,
    DEFAULT_DATE2,
    DEFAULT_LIST_LIMIT,
    DIMENSIONS_PATTERN,
    MAX_LIST_LIMIT,
    METRICS_PATTERN,
    YandexMetricaClient,
)
from agentsfera_mcp.yandex_metrica.format import (
    format_counter_info,
    format_counters,
    format_goals,
    format_stats,
)

SERVER_NAME = "agentsfera-yandex-metrica"
INSTRUCTIONS = (
    "Yandex Metrica API connector. YANDEX_METRICA_TOKEN is sent in the Authorization: OAuth header. "
    "Use yandex_metrica_list_counters to find a counter id, then yandex_metrica_get_counter, "
    "yandex_metrica_list_goals and yandex_metrica_get_stats for that counter. "
    "Stats metrics and dimensions use Metrica attribute names without spaces, such as ym:s:visits, ym:s:users, "
    "ym:s:pageviews, ym:s:bounceRate and ym:s:trafficSource (up to 20 metrics and 10 dimensions per request). "
    "date1 and date2 accept YYYY-MM-DD, today, yesterday or ndaysAgo (for example 6daysAgo). "
    "filters is a Metrica segmentation expression, for example ym:s:trafficSource=='organic'. "
    "Stats return at most 100 rows per call (limit 1 to 100) while total_rows reports the full row count. "
    "All tools are read-only and never change counters, goals or settings."
)

FILTER_MAX_LENGTH = 10000

ClientFactory = Callable[[], YandexMetricaClient]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the Yandex Metrica MCP server; the client is created lazily so a missing token surfaces as a tool error."""
    cached: list[YandexMetricaClient] = []

    def get_client() -> YandexMetricaClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(YandexMetricaClient.from_env())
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
    def yandex_metrica_list_counters(
        search: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=255,
                description="Optional text matched by Metrica against counter ids, names, site addresses and additional addresses.",
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of counters to return, 1 to 100."),
        ] = DEFAULT_LIST_LIMIT,
    ) -> str:
        """Return Yandex Metrica counters available to the token (GET /management/v1/counters) with id, name, site, status, type and permission."""
        return json_result(format_counters(get_client().list_counters(search=search, limit=limit)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def yandex_metrica_get_counter(
        counter_id: Annotated[
            int,
            Field(ge=1, description="Yandex Metrica counter id, for example 44147844."),
        ],
    ) -> str:
        """Return a Yandex Metrica counter (GET /management/v1/counter/{counterId}) with id, name, site, status, time zone and owner."""
        return json_result(format_counter_info(get_client().get_counter(counter_id)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def yandex_metrica_list_goals(
        counter_id: Annotated[
            int,
            Field(ge=1, description="Yandex Metrica counter id whose goals should be listed."),
        ],
    ) -> str:
        """Return non-deleted goals of a Yandex Metrica counter (GET /management/v1/counter/{counterId}/goals) with id, name, type, status and conditions."""
        return json_result(format_goals(get_client().list_goals(counter_id)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def yandex_metrica_get_stats(
        counter_id: Annotated[
            int,
            Field(ge=1, description="Yandex Metrica counter id."),
        ],
        metrics: Annotated[
            str,
            Field(
                max_length=2000,
                pattern=METRICS_PATTERN,
                description="Comma-separated Metrica metrics without spaces, 1 to 20 items, for example ym:s:visits,ym:s:users. Each item has the form ym:<scope>:<name> such as ym:s:, ym:pv: or ym:ad:.",
            ),
        ],
        date1: Annotated[
            str,
            Field(
                pattern=DATE_PATTERN,
                description="Start date: YYYY-MM-DD, today, yesterday or ndaysAgo (for example 6daysAgo).",
            ),
        ] = DEFAULT_DATE1,
        date2: Annotated[
            str,
            Field(
                pattern=DATE_PATTERN,
                description="End date: YYYY-MM-DD, today, yesterday or ndaysAgo (for example today).",
            ),
        ] = DEFAULT_DATE2,
        dimensions: Annotated[
            str | None,
            Field(
                max_length=1000,
                pattern=DIMENSIONS_PATTERN,
                description="Optional comma-separated Metrica dimensions without spaces, up to 10 items, for example ym:s:trafficSource or ym:s:date.",
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of report rows to return, 1 to 100."),
        ] = DEFAULT_LIST_LIMIT,
        filters: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=FILTER_MAX_LENGTH,
                description="Optional Metrica segmentation expression, for example ym:s:trafficSource=='organic' AND ym:s:isRobot=='No'.",
            ),
        ] = None,
    ) -> str:
        """Return a Yandex Metrica report table (GET /stat/v1/data) for one counter: rows of dimensions and metrics, totals, total_rows, dates and sampling flags."""
        return json_result(
            format_stats(
                get_client().get_stats(
                    counter_id=counter_id,
                    metrics=metrics,
                    date1=date1,
                    date2=date2,
                    dimensions=dimensions,
                    limit=limit,
                    filters=filters,
                )
            )
        )

    return mcp


mcp = build_server()
