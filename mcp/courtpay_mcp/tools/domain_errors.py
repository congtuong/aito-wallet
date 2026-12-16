"""Turn domain validation errors into the MCP failure envelope.

The mutation tools raise ``ValueError`` for problems the *user* can fix:
an unknown participant, duplicate names, a split that does not add up.
FastMCP answers such a raise with HTTP 400, and the Agno MCP client
replaces that with "the server may be unreachable or the request timed
out" — so the model never sees the sentence that explains what to change.

The read tools already speak ``{success, message, data}``. This decorator
gives the write tools the same vocabulary: a domain error becomes
``{"success": False, "message": <the real reason>}`` and reaches the
model as ordinary tool output. Anything that is not a domain error —
a bug, a database outage — still raises, because it must reach the
server log rather than be retold to the user as advice.
"""

from __future__ import annotations

import functools
from collections.abc import Awaitable, Callable
from typing import Any

from courtpay_mcp.tools._response import fail

ToolCall = Callable[..., Awaitable[dict[str, Any]]]


def failure_envelope(tool: ToolCall) -> ToolCall:
    """Return a tool that reports domain errors as a ``fail()`` envelope."""

    @functools.wraps(tool)
    async def wrapper(*args: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            return await tool(*args, **kwargs)
        except ValueError as exc:
            return fail(str(exc))

    wrapper.__failure_envelope__ = True  # type: ignore[attr-defined]
    return wrapper
