"""Yandex Tracker API v3 tools exposed by the AgentSfera Yandex Tracker MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.runtime import create_server, json_result
from agentsfera_mcp.yandex_tracker.client import (
    DEFAULT_LIST_LIMIT,
    MAX_LIST_LIMIT,
    YandexTrackerClient,
)
from agentsfera_mcp.yandex_tracker.format import (
    format_issue,
    format_issue_list,
    format_myself,
    format_queue_list,
)

SERVER_NAME = "agentsfera-yandex-tracker"
INSTRUCTIONS = (
    "Yandex Tracker API v3 connector (https://api.tracker.yandex.net/v3). "
    "YANDEX_TRACKER_TOKEN is sent in the Authorization header: OAuth tokens use the documented OAuth scheme, "
    "and Yandex Cloud IAM tokens use Bearer via YANDEX_TRACKER_AUTH_SCHEME=Bearer. "
    "YANDEX_TRACKER_ORG_ID is required and sent in X-Org-ID for Yandex 360 for Business organizations "
    "or in X-Cloud-Org-ID via YANDEX_TRACKER_ORG_HEADER=X-Cloud-Org-ID for Yandex Cloud organizations. "
    "yandex_tracker_list_issues calls POST /issues/_search with perPage and page query parameters, "
    "then either a Tracker query-language string or a filter built from queue, status and assignee; "
    "the two forms cannot be combined. "
    "Read-only tools never change Tracker state; yandex_tracker_create_issue creates a new issue in the given queue."
)

ClientFactory = Callable[[], YandexTrackerClient]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the Yandex Tracker MCP server; the client is created lazily so missing env vars surface as a tool error."""
    cached: list[YandexTrackerClient] = []

    def get_client() -> YandexTrackerClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(YandexTrackerClient.from_env())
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
    def yandex_tracker_get_myself() -> str:
        """Check that YANDEX_TRACKER_TOKEN and YANDEX_TRACKER_ORG_ID are valid and return the current user: uid, login, display name, email and admin flag (GET /v3/myself)."""
        return json_result(format_myself(get_client().get_myself()))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def yandex_tracker_list_issues(
        query: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=1000,
                description=(
                    "Optional Tracker query-language expression, for example 'Queue: TEST \"Sort by\": Updated DESC'. "
                    "Do not combine with queue, status or assignee."
                ),
            ),
        ] = None,
        queue: Annotated[
            str | None,
            Field(min_length=1, max_length=50, description="Optional queue key filter, for example TEST."),
        ] = None,
        status: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=50,
                description="Optional status filter: status key like open or closed, or its name.",
            ),
        ] = None,
        assignee: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=50,
                description="Optional assignee filter: user uid or login; use empty() for issues without an assignee.",
            ),
        ] = None,
        page: Annotated[
            int,
            Field(ge=1, description="Result page number starting from 1."),
        ] = 1,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of issues to return, 1 to 50."),
        ] = DEFAULT_LIST_LIMIT,
    ) -> str:
        """Search Yandex Tracker issues (POST /v3/issues/_search) with a query string or queue/status/assignee filter; returns one page with key, summary, status, queue, type, priority, assignee and dates."""
        return json_result(
            format_issue_list(
                get_client().search_issues(
                    query=query,
                    queue=queue,
                    status=status,
                    assignee=assignee,
                    page=page,
                    limit=limit,
                )
            )
        )

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def yandex_tracker_get_issue(
        issue_key: Annotated[
            str,
            Field(
                min_length=1,
                max_length=50,
                pattern=r"^[A-Za-z0-9_-]+$",
                description="Issue key like TEST-1 or the numeric issue id.",
            ),
        ],
    ) -> str:
        """Return one Yandex Tracker issue by key (GET /v3/issues/{key}) with summary, status, queue, type, priority, assignee, parent, creator, dates, tags and clipped description."""
        return json_result(format_issue(get_client().get_issue(issue_key)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
    )
    def yandex_tracker_create_issue(
        queue: Annotated[
            str,
            Field(
                min_length=1,
                max_length=50,
                pattern=r"^[A-Za-z0-9_-]+$",
                description="Key of the queue to create the issue in, for example TEST.",
            ),
        ],
        summary: Annotated[
            str,
            Field(min_length=1, max_length=255, description="Issue title, 1 to 255 characters."),
        ],
        description: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=4000,
                description="Optional issue description in Tracker text or YFM markup, up to 4000 characters.",
            ),
        ] = None,
        issue_type: Annotated[
            str | None,
            Field(
                min_length=1,
                max_length=50,
                description="Optional issue type key such as task, bug or story; omit for the queue default type.",
            ),
        ] = None,
    ) -> str:
        """Create a Yandex Tracker issue (POST /v3/issues) in the given queue and return its key, id, queue, status and type. The issue appears in Tracker immediately."""
        issue = get_client().create_issue(
            queue=queue,
            summary=summary,
            description=description,
            issue_type=issue_type,
        )
        return json_result(format_issue(issue))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def yandex_tracker_list_queues(
        page: Annotated[
            int,
            Field(ge=1, description="Result page number starting from 1."),
        ] = 1,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of queues to return, 1 to 50."),
        ] = DEFAULT_LIST_LIMIT,
    ) -> str:
        """Return one page of Yandex Tracker queues (GET /v3/queues) with key, id, name, description and owner."""
        return json_result(format_queue_list(get_client().list_queues(page=page, limit=limit)))

    return mcp


mcp = build_server()
