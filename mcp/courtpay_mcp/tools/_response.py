"""Structured response helpers for MCP tools.

Every tool returns a dict envelope:
    {"success": True/False, "message": "...", "data": {...} | None}

- `message`: human-readable summary the LLM can relay to the user
- `data`: machine-parseable fields (IDs, amounts) for action chaining
"""

from typing import Any, TypedDict


class ToolResponse(TypedDict):
    success: bool
    message: str
    data: dict[str, Any] | None


def ok(message: str, data: dict[str, Any] | None = None) -> ToolResponse:
    """Return a success envelope."""
    return {"success": True, "message": message, "data": data}


def fail(message: str) -> ToolResponse:
    """Return an error envelope."""
    return {"success": False, "message": message, "data": None}
