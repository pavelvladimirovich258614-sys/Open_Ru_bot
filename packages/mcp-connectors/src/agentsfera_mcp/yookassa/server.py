"""YooKassa API v3 tools exposed by the AgentSfera YooKassa MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Literal

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.runtime import create_server, json_result
from agentsfera_mcp.yookassa.client import (
    DEFAULT_LIST_LIMIT,
    MAX_LIST_LIMIT,
    YooKassaClient,
)
from agentsfera_mcp.yookassa.format import (
    format_payment,
    format_payment_page,
    format_refund,
    format_refund_page,
)

SERVER_NAME = "agentsfera-yookassa"
INSTRUCTIONS = (
    "YooKassa API v3 read-only connector. YOOKASSA_SHOP_ID and YOOKASSA_SECRET_KEY are sent as HTTP Basic auth; "
    "the shop ID and secret key are never returned in results or errors. "
    "Payment statuses are pending, waiting_for_capture, succeeded and canceled; refund statuses are pending, "
    "succeeded and canceled. List tools return 1 to 100 objects per page (default 10) sorted newest first; when "
    "another page exists the result contains next_cursor, pass it as cursor to get the next page. "
    "created_at_gte and created_at_lte filter by creation time in ISO 8601 format. "
    "All tools only read payments and refunds and never create, capture, cancel or refund payments."
)

ClientFactory = Callable[[], YooKassaClient]

PaymentStatus = Literal["pending", "waiting_for_capture", "succeeded", "canceled"]
RefundStatus = Literal["pending", "succeeded", "canceled"]

ObjectId = Annotated[
    str,
    Field(
        min_length=36,
        max_length=36,
        pattern=r"^[0-9A-Za-z-]+$",
        description="36-character YooKassa object id (UUID).",
    ),
]

ObjectIdFilter = Annotated[
    str | None,
    Field(
        min_length=36,
        max_length=36,
        pattern=r"^[0-9A-Za-z-]+$",
        description="Optional 36-character YooKassa object id filter (UUID).",
    ),
]

CreatedAt = Annotated[
    str | None,
    Field(
        min_length=20,
        max_length=40,
        pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$",
        description="Optional creation time bound in ISO 8601 format with a timezone, for example 2026-01-31T23:59:59.000Z.",
    ),
]

Cursor = Annotated[
    str | None,
    Field(
        min_length=1,
        max_length=255,
        description="Optional cursor: pass next_cursor from the previous page to continue; omit it for the first page.",
    ),
]

READ_ONLY = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=True,
)


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the YooKassa MCP server; the client is created lazily so missing credentials surface as a tool error."""
    cached: list[YooKassaClient] = []

    def get_client() -> YooKassaClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(YooKassaClient.from_env())
        return cached[0]

    mcp = create_server(SERVER_NAME, INSTRUCTIONS)

    @mcp.tool(annotations=READ_ONLY)
    def yookassa_get_payment(
        payment_id: Annotated[
            ObjectId,
            Field(description="YooKassa payment id (UUID, 36 characters) from a webhook, the dashboard or a list call."),
        ],
    ) -> str:
        """Return one YooKassa payment (GET /payments/{payment_id}) with status, amount, paid flag, payment method, key dates, cancellation details and metadata."""
        return json_result(format_payment(get_client().get_payment(payment_id)))

    @mcp.tool(annotations=READ_ONLY)
    def yookassa_list_payments(
        status: Annotated[
            PaymentStatus | None,
            Field(description="Optional payment status filter: pending, waiting_for_capture, succeeded or canceled."),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of payments to return, 1 to 100."),
        ] = DEFAULT_LIST_LIMIT,
        cursor: Annotated[
            Cursor,
            Field(description="Optional cursor: pass next_cursor from the previous page to continue; omit it for the first page."),
        ] = None,
        created_at_gte: Annotated[
            CreatedAt,
            Field(description="Optional lower bound for payment creation time, ISO 8601 with timezone, sent as created_at.gte."),
        ] = None,
        created_at_lte: Annotated[
            CreatedAt,
            Field(description="Optional upper bound for payment creation time, ISO 8601 with timezone, sent as created_at.lte."),
        ] = None,
    ) -> str:
        """Return YooKassa payments (GET /payments) newest first, optionally filtered by status and creation time, with next_cursor when another page exists."""
        return json_result(
            format_payment_page(
                get_client().list_payments(
                    status=status,
                    limit=limit,
                    cursor=cursor,
                    created_at_gte=created_at_gte,
                    created_at_lte=created_at_lte,
                )
            )
        )

    @mcp.tool(annotations=READ_ONLY)
    def yookassa_get_refund(
        refund_id: Annotated[
            ObjectId,
            Field(description="YooKassa refund id (UUID, 36 characters)."),
        ],
    ) -> str:
        """Return one YooKassa refund (GET /refunds/{refund_id}) with status, payment id, amount, description, creation time and cancellation details."""
        return json_result(format_refund(get_client().get_refund(refund_id)))

    @mcp.tool(annotations=READ_ONLY)
    def yookassa_list_refunds(
        status: Annotated[
            RefundStatus | None,
            Field(description="Optional refund status filter: pending, succeeded or canceled."),
        ] = None,
        payment_id: Annotated[
            ObjectIdFilter,
            Field(description="Optional payment id (UUID, 36 characters) to return only refunds of that payment."),
        ] = None,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of refunds to return, 1 to 100."),
        ] = DEFAULT_LIST_LIMIT,
        cursor: Annotated[
            Cursor,
            Field(description="Optional cursor: pass next_cursor from the previous page to continue; omit it for the first page."),
        ] = None,
        created_at_gte: Annotated[
            CreatedAt,
            Field(description="Optional lower bound for refund creation time, ISO 8601 with timezone, sent as created_at.gte."),
        ] = None,
        created_at_lte: Annotated[
            CreatedAt,
            Field(description="Optional upper bound for refund creation time, ISO 8601 with timezone, sent as created_at.lte."),
        ] = None,
    ) -> str:
        """Return YooKassa refunds (GET /refunds) newest first, optionally filtered by status, payment id and creation time, with next_cursor when another page exists."""
        return json_result(
            format_refund_page(
                get_client().list_refunds(
                    status=status,
                    payment_id=payment_id,
                    limit=limit,
                    cursor=cursor,
                    created_at_gte=created_at_gte,
                    created_at_lte=created_at_lte,
                )
            )
        )

    return mcp


mcp = build_server()
