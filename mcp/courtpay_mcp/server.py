"""The MCP server instance and the database session factory.

Both live in their own module so that ``courtpay_mcp.main`` (which mounts
the HTTP app), the per-domain tool modules (which register their tools on
the server) and the tests (which patch the session) can all reach them
without a circular import.
"""

import sys
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer

from courtpay_mcp.database import async_session

mcp = MCPServer("badminton-tools")


@asynccontextmanager
async def _default_session_factory():
    """The production session: a fresh session per tool call."""
    async with async_session() as session:
        yield session


# The factory every tool opens its session with. Tests replace this to
# point the tools at a test session; ``courtpay_mcp.main.get_db`` is the
# same object, so patching either one swaps the session for every tool.
session_factory = _default_session_factory


@asynccontextmanager
async def get_db():
    """Get database session for MCP tools.

    This is the single place the session is created: the tool modules
    resolve it at call time, so patching this one function swaps the
    session for every tool.
    """
    async with session_factory() as session:
        yield session


def current_db():
    """The session context manager the tool modules should open.

    ``courtpay_mcp.main`` owns the session factory; the tools look it up
    at call time so that patching ``courtpay_mcp.main.get_db`` swaps the
    session for every tool. The lookup goes through ``sys.modules`` on
    purpose: a static import of ``main`` here would close a cycle
    (``main`` imports the tool modules to register their tools).
    """
    return sys.modules["courtpay_mcp.main"].get_db()
