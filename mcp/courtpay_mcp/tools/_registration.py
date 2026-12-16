"""Shared registration decorator for MCP tools.

Every registered tool speaks one failure vocabulary: domain ``ValueError``
becomes the ``{success, message, data}`` envelope. The implementation
unwrappers can still raise ``ValueError`` for unit tests; the HTTP-facing
tool the model calls never does.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from courtpay_mcp.server import mcp
from courtpay_mcp.tools.domain_errors import failure_envelope


def mcp_tool(function: Callable[..., Any]):
    """Register ``function`` with MCP and wrap domain errors once."""
    wrapped = (
        function
        if getattr(function, "__failure_envelope__", False)
        else failure_envelope(function)
    )
    return mcp.tool()(wrapped)
