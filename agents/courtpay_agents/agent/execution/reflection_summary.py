"""Tool-call summaries and the reflection record built from them.

The summary shape is consumed by the front-end execution-state UI, so the
dict keys stay exactly as they were.
"""
from __future__ import annotations

import json
from typing import Any

from courtpay_agents.agent.execution.types import PendingActionType


# ---- Tool-call summary helpers (unchanged shape — front-end consumes the dict) ----


def _user_intent(messages: list[Any] | None) -> str:
    if not messages:
        return ""
    for message in reversed(messages):
        if getattr(message, "role", None) == "user":
            content = getattr(message, "content", None)
            if content:
                return str(content).strip()
    return ""


# Public alias for backward compat (tests import this name).
_extract_user_intent = _user_intent


# The MCP client returns failed calls as text, not by raising: the result is
# "Error from MCP tool 'get_balance': [TextContent(type='text', text='Error
# executing tool get_balance', ...)]" while tool_call_error stays False.
# Parsing that as "not JSON → success" recorded failed calls as successes.
_MCP_ERROR_MARKERS = ("Error from MCP tool", "Error executing tool")


def _is_tool_success(result: str | None) -> bool:
    if not result:
        return True
    if isinstance(result, dict):
        return result.get("success") is not False
    text = str(result)
    if any(marker in text for marker in _MCP_ERROR_MARKERS):
        return False
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return True
    if isinstance(parsed, dict):
        return parsed.get("success") is not False
    return True


def _error_hint_from_payload(payload: Any) -> Any:
    """The `message`/`error` field of a tool-result payload."""
    return payload.get("message") or payload.get("error")


def _extract_error_hint(result: str | None) -> str | None:
    if not result:
        return None
    if isinstance(result, dict):
        return _error_hint_from_payload(result)
    try:
        parsed = json.loads(result)
        return _error_hint_from_payload(parsed)
    except (json.JSONDecodeError, TypeError):
        return result[:200] if result else None


def _tool_display_name(tool: Any) -> str:
    return getattr(tool, "tool_name", None) or "unknown"


def _tool_display_args(tool: Any) -> dict[str, Any]:
    return getattr(tool, "tool_args", None) or {}


def _tool_call_succeeded(tool: Any, result: str | None) -> bool:
    has_error = getattr(tool, "tool_call_error", False) is True
    return not has_error and _is_tool_success(result)


def _summarize_tool_calls(tools: list[Any] | None) -> list[dict[str, Any]]:
    summary: list[dict[str, Any]] = []
    for tool in tools or []:
        result = getattr(tool, "result", None)
        success = _tool_call_succeeded(tool, result)
        summary.append({
            "name": _tool_display_name(tool),
            "args": _tool_display_args(tool),
            "success": success,
            "error_hint": None if success else _extract_error_hint(result),
        })
    return summary


def _count_recovery_attempts(session_state: dict[str, Any] | None) -> int:
    if not session_state:
        return 0
    pending = session_state.get("execution_state", {}).get("pending_action")
    if pending and pending.get("type") == PendingActionType.RETRYABLE_TOOL_PLAN.value:
        return pending.get("attempts", 0)
    return 0


def _build_reflection_record(
    run_output: Any,
    tool_summary: list[dict[str, Any]],
    recovery_attempts: int,
) -> dict[str, Any]:
    failures = [t for t in tool_summary if not t["success"]]
    return {
        "run_id": getattr(run_output, "run_id", None),
        "session_id": getattr(run_output, "session_id", None),
        "user_intent": _user_intent(getattr(run_output, "messages", None)),
        "tools_called": tool_summary,
        "success": len(failures) == 0,
        "failures": [
            {"tool": f["name"], "reason": f["error_hint"]} for f in failures
        ],
        "recovery_attempts": recovery_attempts,
        "skill_suggestion": None,
        "created_at": None,
    }


# ---- Helpers (used by tests + legacy callers) ----

def _extract_final_response(run_output: Any) -> str:
    messages = getattr(run_output, "messages", None)
    if not messages:
        return ""
    for message in reversed(messages):
        if getattr(message, "role", None) == "assistant":
            content = getattr(message, "content", None)
            if content:
                return str(content).strip()
    return ""
