"""Telegram Bot API tools exposed by the AgentSfera Telegram MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Literal

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.runtime import create_server, json_result
from agentsfera_mcp.telegram.client import TelegramClient
from agentsfera_mcp.telegram.format import format_bot, format_chat, format_message, format_updates

SERVER_NAME = "agentsfera-telegram"
INSTRUCTIONS = (
    "Telegram Bot API connector for a bot created in @BotFather. "
    "chat_id accepts a numeric id (for example -1001234567890) or a public @channel username; "
    "the bot must already have access to the chat, so a user has to start the bot or an admin has to add it to the chat before it can read or post there. "
    "Message text is limited to 4096 characters. "
    "Read-only tools do not change Telegram state; telegram_send_message posts a message on behalf of the bot."
)

ClientFactory = Callable[[], TelegramClient]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the Telegram MCP server; the client is created lazily so a missing token surfaces as a tool error."""
    cached: list[TelegramClient] = []

    def get_client() -> TelegramClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(TelegramClient.from_env())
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
    def telegram_get_me() -> str:
        """Check that TELEGRAM_BOT_TOKEN is valid and return the bot's id, username and name."""
        return json_result(format_bot(get_client().get_me()))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
    )
    def telegram_send_message(
        chat_id: Annotated[
            str,
            Field(min_length=1, description="Numeric chat id or public @channel username. The bot must have access to the chat."),
        ],
        text: Annotated[
            str,
            Field(min_length=1, max_length=4096, description="Message text, 1 to 4096 characters."),
        ],
        parse_mode: Annotated[
            Literal["HTML", "MarkdownV2"] | None,
            Field(description="How to parse the text: HTML or MarkdownV2. Omit to send plain text."),
        ] = None,
        disable_notification: Annotated[
            bool,
            Field(description="Send the message silently, without a notification sound on the recipient's device."),
        ] = False,
        disable_web_page_preview: Annotated[
            bool,
            Field(description="Do not show a link preview for the first URL in the text."),
        ] = False,
    ) -> str:
        """Send a text message to a Telegram chat and return its message_id, chat reference and date."""
        message = get_client().send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=parse_mode,
            disable_notification=disable_notification,
            disable_web_page_preview=disable_web_page_preview,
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
    def telegram_get_chat(
        chat_id: Annotated[
            str,
            Field(min_length=1, description="Numeric chat id or public @channel username."),
        ],
    ) -> str:
        """Return a chat's id, type, title and username; use it to resolve a @username before sending."""
        return json_result(format_chat(get_client().get_chat(chat_id)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def telegram_get_updates(
        offset: Annotated[
            int | None,
            Field(description="Identifier of the first update to return, usually one more than the highest processed update_id. Pass next_offset from the previous call to acknowledge older updates."),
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
        """Fetch incoming updates (messages, channel posts, callback queries) for the bot as a compact summary list. Fails while a webhook is configured for the bot."""
        updates = get_client().get_updates(offset=offset, limit=limit, timeout=timeout)
        return json_result(format_updates(updates))

    return mcp


mcp = build_server()
