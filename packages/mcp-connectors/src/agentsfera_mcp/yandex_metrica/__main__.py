"""Entry point for ``python -m agentsfera_mcp.yandex_metrica``."""

from agentsfera_mcp.yandex_metrica.server import mcp


def main() -> None:
    # FastMCP 3.2.0 requests PyPI for an update check while rendering its banner; connectors make no external calls at startup.
    mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
