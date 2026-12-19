"""VK API tools exposed by the AgentSfera VK MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.runtime import create_server, json_result
from agentsfera_mcp.vk.client import VkClient
from agentsfera_mcp.vk.format import format_group, format_sent_message, format_user, format_users

SERVER_NAME = "agentsfera-vk"
INSTRUCTIONS = (
    "VK API connector. The access key from VK_ACCESS_TOKEN is sent in the Authorization header. "
    "users.get and groups.getById accept user, community or service access keys; "
    "vk_send_message calls messages.send, which VK documents for a community access key with the messages permission. "
    "peer_id is a destination: a user ID (for example 12345), a chat (2000000000 + chat_id) or a community (-community_id). "
    "Message text is limited to 9000 characters. "
    "Read-only tools do not change VK state; vk_send_message sends a message on behalf of the token owner."
)

ClientFactory = Callable[[], VkClient]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the VK MCP server; the client is created lazily so a missing token surfaces as a tool error."""
    cached: list[VkClient] = []

    def get_client() -> VkClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(VkClient.from_env())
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
    def vk_get_me() -> str:
        """Check that VK_ACCESS_TOKEN is valid and return the token owner's user card."""
        return json_result(format_user(get_client().get_me()))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def vk_get_user(
        user_ids: Annotated[
            str,
            Field(
                min_length=1,
                max_length=1000,
                description="Comma-separated VK user IDs or screen names, for example 12345,durov.",
            ),
        ],
    ) -> str:
        """Return VK user cards with id, name, screen_name and city for the given user IDs or screen names."""
        return json_result(format_users(get_client().get_user(user_ids)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
    )
    def vk_send_message(
        message: Annotated[
            str,
            Field(min_length=1, max_length=9000, description="Message text, 1 to 9000 characters."),
        ],
        peer_id: Annotated[
            int | None,
            Field(
                description=(
                    "Destination ID: a user ID, 2000000000 + chat_id for a chat, or -community_id for a community. "
                    "Provide exactly one of peer_id or user_id."
                )
            ),
        ] = None,
        user_id: Annotated[
            int | None,
            Field(ge=1, description="Recipient user ID for a community access key. Provide exactly one of peer_id or user_id."),
        ] = None,
        random_id: Annotated[
            int | None,
            Field(
                ge=1,
                le=2147483647,
                description="Unique message identifier to avoid resending, 1 to 2147483647. Generated automatically when omitted.",
            ),
        ] = None,
        dont_parse_links: Annotated[
            bool,
            Field(description="Do not attach a snippet preview to links in the message."),
        ] = False,
        disable_mentions: Annotated[
            bool,
            Field(description="Do not notify mentioned users."),
        ] = False,
    ) -> str:
        """Send a text message to a VK user, chat or community and return its message_id. Requires a community access key with the messages permission."""
        message_id = get_client().send_message(
            message=message,
            peer_id=peer_id,
            user_id=user_id,
            random_id=random_id,
            dont_parse_links=dont_parse_links,
            disable_mentions=disable_mentions,
        )
        return json_result(format_sent_message(message_id, peer_id=peer_id, user_id=user_id))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def vk_get_group(
        group_id: Annotated[
            str,
            Field(
                min_length=1,
                max_length=100,
                description="VK community numeric ID or screen name, for example 555 or agentsfera.",
            ),
        ],
    ) -> str:
        """Return a VK community card with id, name, screen_name, members_count and description."""
        return json_result(format_group(get_client().get_group(group_id)))

    return mcp


mcp = build_server()
