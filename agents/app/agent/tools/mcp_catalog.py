"""The catalogue of tools the MCP server actually offers.

The skill files carry the allowed tools of each module. Those lists can
drift from the server: a tool that no longer exists makes agno refuse to
connect ("Failed to get tools for MCPTools"), and the agent then runs with
no tools at all — the assistant answers "I could not look that up" instead
of failing loudly.

This module asks the server once per process which tools it has, so the
routing can intersect the module's list with reality and log what does
not exist.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from functools import lru_cache

from app.config import settings

logger = logging.getLogger(__name__)

# How long to wait for the tool list. The server is local, so this is
# generous enough for a cold start and short enough not to stall a chat.
_CATALOG_TIMEOUT_SECONDS = 10.0


@asynccontextmanager
async def mcp_session(headers: dict[str, str] | None = None):
    """Open a session against the MCP server.

    The MCP client takes its headers on the HTTP client, not on the
    transport, so the headers are attached there.
    """
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    try:
        import httpx2 as httpx_mod
    except ImportError:  # pragma: no cover - the client ships its own fork
        import httpx as httpx_mod  # type: ignore[no-redef]

    client = httpx_mod.AsyncClient(headers=headers or {}, timeout=30.0)
    try:
        async with streamable_http_client(settings.MCP_URL, http_client=client) as (
            read,
            write,
            *_,
        ):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    finally:
        await client.aclose()


async def _fetch_tool_names() -> frozenset[str]:
    async with mcp_session({"X-MCP-API-Key": settings.MCP_API_KEY or ""}) as session:
        result = await session.list_tools()
        return frozenset(tool.name for tool in result.tools)


@lru_cache(maxsize=1)
def available_tool_names() -> frozenset[str]:
    """The tool names the MCP server offers (empty when it is unreachable)."""
    try:
        return asyncio.run(
            asyncio.wait_for(_fetch_tool_names(), timeout=_CATALOG_TIMEOUT_SECONDS)
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("MCP tool catalogue unavailable: %s", exc)
        return frozenset()


def resolve_tool_list(tools: tuple[str, ...]) -> tuple[list[str], list[str]]:
    """Split the requested tools into the ones that exist and the ones that don't.

    An empty catalogue means the server could not be reached — in that case
    the request is passed through unchanged, because refusing to expose
    anything would leave the assistant without tools.
    """
    catalogue = available_tool_names()
    if not catalogue:
        return list(tools), []

    known = [tool for tool in tools if tool in catalogue]
    missing = [tool for tool in tools if tool not in catalogue]
    if missing:
        logger.warning("Tools not offered by the MCP server, skipped: %s", ", ".join(missing))
    return known, missing
