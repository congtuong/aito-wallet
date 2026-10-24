"""Low-level helpers shared by the reflection modules.

Leaf module: the reflection concern modules import these helpers, never
each other.
"""
from __future__ import annotations

import uuid
from typing import Any


def _args_safely(call: dict[str, Any]) -> dict[str, Any]:
    args = call.get("args")
    return args if isinstance(args, dict) else {}


def _context_user_id(agent: Any) -> str:
    """The user_id carried by the agent context."""
    ctx = getattr(agent, "context", None) or {}
    user_id = ctx.get("user_id")
    if isinstance(user_id, str) and user_id:
        return user_id
    return ""


def _get_user_id(agent: Any) -> str:
    """Get authenticated user_id from agent context or session_state.

    Returns "" if no real user_id is present (e.g. mocked agent in tests).
    """
    context_user_id = _context_user_id(agent)
    if context_user_id:
        return context_user_id
    state = getattr(agent, "session_state", {}) or {}
    raw = state.get("user_id", "")
    return raw if isinstance(raw, str) else ""


def _get_member_id(agent: Any) -> str:
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("member_id", ""))


def _get_tenant_id(agent: Any) -> str:
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("tenant_id", ""))


def _resolve_uuid(val: Any) -> uuid.UUID | str:
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(val)
    except (ValueError, TypeError):
        return str(val)
