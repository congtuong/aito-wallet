"""Tool descriptions, snapshotted from the MCP server.

The router searches tool descriptions, so its index needs the text the
model actually sees. The MCP server is the only source of that text; this
module keeps a checked-in snapshot of ``tools/list`` and a refresh entry
point for when the tools change.

Usage::

    python -m courtpay_agents.agent.tools.tool_catalog > tool_catalog.json
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

CATALOG_PATH = Path(__file__).with_name("tool_catalog.json")


@lru_cache(maxsize=1)
def tool_descriptions() -> dict[str, str]:
    """Tool name -> description, empty when no snapshot is checked in."""
    try:
        raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(name): str(text) for name, text in raw.items() if text}


async def fetch_tool_descriptions() -> dict[str, str]:
    """The live descriptions from the MCP server (async).

    Used to regenerate the snapshot; routing itself only reads the file, so
    it stays sync and works when the server is down.
    """
    from courtpay_agents.agent.tools.mcp_catalog import mcp_session
    from courtpay_agents.config import settings

    async with mcp_session(
        {
            "Host": "localhost:8002",
            "X-MCP-API-Key": settings.MCP_API_KEY or "",
        }
    ) as session:
        result = await session.list_tools()
        return {tool.name: tool.description or "" for tool in result.tools}


def _main() -> None:
    import asyncio

    print(
        json.dumps(
            asyncio.run(fetch_tool_descriptions()),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    _main()
