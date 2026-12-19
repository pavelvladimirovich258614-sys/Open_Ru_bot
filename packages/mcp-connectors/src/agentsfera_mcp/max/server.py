"""MAX Bot API tools exposed by the AgentSfera MAX MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Literal

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.max.client import MaxClient
from agentsfera_mcp.max.format import format_bot, format_chat, format_members, format_message, format_updates
from agentsfera_mcp.runtime import create_server, json_result

SERVER_NAME = "agentsfera-max"
INSTRUCTIONS = (
    "MAX Bot API connector for a bot created in MAX for Business. "
    "The token from MAX_BOT_TOKEN is sent in the Authorization header. "
    "max_send_message needs exactly one of user_id (direct dialog) or chat_id (group chat or channel); "
    "a user has to start the bot or an administrator has to add it to the chat before it can read or post there. "
    "Message text is limited to 4000 characters and MAX allows no more than two messages per second in one chat. "
    "max_get_chat_members requires the bot to be an administrator of the chat. "
    "max_get_updates uses long polling, which MAX recommends for development and testing only; the returned marker acknowledges fetched updates. "
    "Read-only tools do not change MAX state; max_send_message posts a message on behalf of the bot."
)

ClientFactory = Callable[[], MaxClient]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the MAX MCP server; the client is created lazily so a missing token surfaces as a tool error."""
    cached: list[MaxClient] = []

    def get_client() -> MaxClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(MaxClient.from_env())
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
    def max_get_me() -> str:
        """Check that MAX_BOT_TOKEN is valid and return the bot's user_id, first name, username and description."""
        return json_result(format_bot(get_client().get_me()))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
    )
    def max_send_message(
        text: Annotated[
            str,
            Field(min_length=1, max_length=4000, description="Message text, 1 to 4000 characters."),
        ],
        user_id: Annotated[
            int | None,
            Field(ge=1, description="Recipient user ID for a direct message. Provide exactly one of user_id or chat_id."),
        ] = None,
        chat_id: Annotated[
            int | None,
            Field(description="Chat or channel ID. Provide exactly one of user_id or chat_id."),
        ] = None,
        notify: Annotated[
            bool,
            Field(description="Deliver a push notification to the recipient. Channels always notify."),
        ] = True,
        format: Annotated[
            Literal["markdown", "html"] | None,
            Field(description="Text markup: markdown or html. Omit to send plain text."),
        ] = None,
        disable_link_preview: Annotated[
            bool,
            Field(description="Do not generate a link preview for URLs in the text."),
        ] = False,
    ) -> str:
        """Send a text message to a MAX user or chat and return the message id, recipient reference and timestamp."""
        message = get_client().send_message(
            text=text,
            user_id=user_id,
            chat_id=chat_id,
            notify=notify,
            format=format,
            disable_link_preview=disable_link_preview,
        )
        return json_result(format_message(message))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def max_get_chat(
        chat_id: Annotated[
            int,
            Field(description="Numeric ID of the MAX group chat or channel."),
        ],
    ) -> str:
        """Return a MAX group chat or channel card: chat_id, type, status, title, participants_count and other details."""
        return json_result(format_chat(get_client().get_chat(chat_id)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def max_get_chat_members(
        chat_id: Annotated[
            int,
            Field(description="Numeric ID of the MAX group chat or channel. The bot must be an administrator there."),
        ],
        marker: Annotated[
            int | None,
            Field(description="Pagination marker from the previous call; omit for the first page."),
        ] = None,
        count: Annotated[
            int | None,
            Field(ge=1, le=100, description="Number of members to return, 1 to 100 (the MAX default is 20)."),
        ] = None,
    ) -> str:
        """List members of a MAX group chat or channel with their ids, names and administrator flags, plus the next marker."""
        return json_result(format_members(get_client().get_chat_members(chat_id, marker=marker, count=count)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
    )
    def max_get_updates(
        marker: Annotated[
            int | None,
            Field(
                description=(
                    "Marker from the previous call; passing it acknowledges earlier updates. "
                    "Omit it to receive only the latest update."
                )
            ),
        ] = None,
        limit: Annotated[
            int | None,
            Field(ge=1, le=100, description="Maximum number of updates to return, 1 to 100."),
        ] = None,
        timeout: Annotated[
            int | None,
            Field(ge=0, le=30, description="Long-polling timeout in seconds, 0 to 30. Use 0 for an immediate response."),
        ] = None,
    ) -> str:
        """Fetch MAX events (messages, callbacks, bot status changes) via long polling as a compact summary list with the next marker."""
        updates = get_client().get_updates(marker=marker, limit=limit, timeout=timeout)
        return json_result(format_updates(updates))

    return mcp


mcp = build_server()
