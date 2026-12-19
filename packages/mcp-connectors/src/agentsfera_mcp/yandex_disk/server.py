"""Yandex Disk REST API tools exposed by the AgentSfera Yandex Disk MCP server."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from agentsfera_mcp.runtime import create_server, json_result
from agentsfera_mcp.yandex_disk.client import (
    DEFAULT_LIST_LIMIT,
    DEFAULT_ROOT_PATH,
    MAX_LIST_LIMIT,
    YandexDiskClient,
)
from agentsfera_mcp.yandex_disk.format import (
    format_disk,
    format_download_link,
    format_listing,
    format_resource_meta,
)

SERVER_NAME = "agentsfera-yandex-disk"
INSTRUCTIONS = (
    "Yandex Disk REST API connector. YANDEX_DISK_TOKEN is sent in the Authorization: OAuth header. "
    "Paths use the Yandex Disk scheme, for example disk:/ for the root folder or disk:/Documents/report.pdf; "
    "the connector URL-encodes path values and lets the API resolve them. "
    "yandex_disk_list returns one page of up to 100 items with total and next_offset, while "
    "yandex_disk_get_resource_meta returns properties of one file or folder without its contents. "
    "yandex_disk_get_download_link returns a short-lived download URL and never downloads file content; "
    "the link is sensitive, expires quickly and requires the same OAuth token to fetch the file. "
    "All tools are read-only and never create, move or delete files or folders."
)

ClientFactory = Callable[[], YandexDiskClient]


def build_server(client_factory: ClientFactory | None = None) -> FastMCP:
    """Build the Yandex Disk MCP server; the client is created lazily so a missing token surfaces as a tool error."""
    cached: list[YandexDiskClient] = []

    def get_client() -> YandexDiskClient:
        if client_factory is not None:
            return client_factory()
        if not cached:
            cached.append(YandexDiskClient.from_env())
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
    def yandex_disk_get_disk_info() -> str:
        """Check that YANDEX_DISK_TOKEN is valid and return disk capacity: total_space, used_space, trash_size, free_space, system_folders and user."""
        return json_result(format_disk(get_client().get_disk_info()))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def yandex_disk_list(
        path: Annotated[
            str,
            Field(
                min_length=1,
                max_length=1024,
                description="Folder path on Yandex Disk, for example disk:/ or disk:/Documents. Defaults to the root disk:/; the API requires path, so it is always sent.",
            ),
        ] = DEFAULT_ROOT_PATH,
        limit: Annotated[
            int,
            Field(ge=1, le=MAX_LIST_LIMIT, description="Maximum number of folder items to return, 1 to 100."),
        ] = DEFAULT_LIST_LIMIT,
        offset: Annotated[
            int | None,
            Field(ge=0, description="Number of folder items to skip; pass next_offset from the previous call to continue."),
        ] = None,
    ) -> str:
        """Return one page of a Yandex Disk folder (GET /resources) with path, name, type, size, created, modified, mime_type and md5 for each item."""
        return json_result(format_listing(get_client().list_resources(path=path, limit=limit, offset=offset)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def yandex_disk_get_resource_meta(
        path: Annotated[
            str,
            Field(
                min_length=1,
                max_length=1024,
                description="Path of a file or folder on Yandex Disk, for example disk:/Documents/report.pdf.",
            ),
        ],
    ) -> str:
        """Return metadata of one Yandex Disk file or folder (GET /resources?path=...) without listing folder contents."""
        return json_result(format_resource_meta(get_client().get_resource_meta(path)))

    @mcp.tool(
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def yandex_disk_get_download_link(
        path: Annotated[
            str,
            Field(
                min_length=1,
                max_length=1024,
                description="Path of the file to download, for example disk:/Documents/report.pdf.",
            ),
        ],
    ) -> str:
        """Return a temporary Yandex Disk download link (GET /resources/download?path=...) with href, method and templated. The file content is not downloaded and the link expires."""
        return json_result(format_download_link(get_client().get_download_link(path)))

    return mcp


mcp = build_server()
