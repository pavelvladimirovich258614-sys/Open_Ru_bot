"""amoCRM API v4 MCP connector (read-only)."""

from agentsfera_mcp.amocrm.client import BASE_URL_ENV, TOKEN_ENV, AmoCRMClient

__all__ = ["BASE_URL_ENV", "TOKEN_ENV", "AmoCRMClient"]
