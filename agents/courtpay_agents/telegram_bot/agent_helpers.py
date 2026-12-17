"""Shared helpers for reading an agent run's state.

Error classification, the persisted pending action, and the agent's event
stream.
"""

from agno.models.message import Message
from typing import Any
import ast
import asyncio
import json
import re
from courtpay_agents.telegram_bot.dependencies import deps
import logging

logger = logging.getLogger("courtpay_agents.telegram_bot.handlers")

# Fallback for a dict repr that ``ast.literal_eval`` cannot parse (for example
# a nested UUID/date object). The gate/MCP envelopes put ``success`` first.
_PYTHON_REPR_FAILURE = re.compile(
    r"""^\{\s*['"]success['"]\s*:\s*False\b"""
)

def _user_facing_error_text(
    error: Exception,
    fallback: str = "❌ Có lỗi xảy ra, vui lòng thử lại.",
) -> str:
    """The reply an actionable failure deserves.

    A missing BYOK key is not a transient error: retrying the same message or
    photo can never work. Telling the user "Có lỗi xảy ra" made them resend
    images against a turn that had no model at all.
    """
    from courtpay_agents.agent.llm.domain import MissingLLMKeyError

    if isinstance(error, MissingLLMKeyError):
        return (
            "❌ Tài khoản chưa có API key cho AI. "
            "Mở ứng dụng → Cài đặt → AI để thêm key rồi gửi lại."
        )
    return fallback


def _is_timeout_error(error: Exception) -> bool:
    """Identify timeout failures from local stream guard or downstream client/tool layers."""
    if isinstance(error, TimeoutError | asyncio.TimeoutError):
        return True

    error_text = str(error).lower()
    return "timed out" in error_text or "timeout" in error_text

def _is_recoverable_agent_error(error: Exception) -> bool:
    """Classify explicit MCP/client 4xx failures that should surface as a short retryable error."""
    error_text = str(error).lower()
    recoverable_markers = (
        "http 400",
        "http 404",
        "400 bad request",
        "404 not found",
        "mcp 400",
        "mcp 404",
    )
    return any(marker in error_text for marker in recoverable_markers)

async def _clear_agno_pending_action(session_id: str) -> None:
    """Clear persisted pending action for a failed Telegram run when possible."""
    from courtpay_agents.agent.db import get_agno_db

    await deps.clear_persisted_pending_action(session_id, get_agno_db())

def _extract_pending_action(session) -> dict | None:
    """Extract the pending action stored on an Agno session, if any."""
    session_data = getattr(session, "session_data", None) or {}
    if not isinstance(session_data, dict):
        return None

    state = session_data.get("session_state", {})
    if not isinstance(state, dict):
        return None

    pending = state.get("execution_state", {}).get("pending_action")
    if isinstance(pending, dict):
        return pending
    return None

async def _has_retryable_tool_plan(session_id: str) -> bool:
    """Check whether the current session has a retryable_tool_plan pending action."""
    from courtpay_agents.agent.db import get_agno_db

    agno_db = get_agno_db()
    try:
        from agno.db.base import SessionType

        session = await agno_db.get_session(session_id=session_id, session_type=SessionType.AGENT)
        if not session:
            return False
        pending = _extract_pending_action(session)
        if pending is None:
            return False
        return pending.get("type") == "retryable_tool_plan"
    except Exception:
        return False

async def _iterate_agent_stream(agent, messages: list[Message], arun_kwargs: dict[str, Any]):
    """Yield stream chunks with per-chunk timeout so stuck runs release Telegram lock."""
    stream = agent.arun(input=messages, **arun_kwargs)
    try:
        while True:
            try:
                chunk = await asyncio.wait_for(
                    anext(stream),
                    timeout=deps.stream_chunk_timeout_seconds(),
                )
            except StopAsyncIteration:
                break
            yield chunk
    finally:
        aclose = getattr(stream, "aclose", None)
        if callable(aclose):
            try:
                await aclose()
            except Exception as close_error:
                logger.warning("Failed to close timed out agent stream: %s", close_error, exc_info=True)

def _is_error_tool_result(result: Any) -> bool:
    """True when a finished tool call carries an error-like result.

    MCP tools return the ``{success: false, message: ...}`` envelope; Agno
    streams that as either a dict or a JSON string depending on the tool, so
    both shapes must be recognized. Without this a blocked/failed call was
    shown as "✅ Thành công" in the Telegram progress log.
    """
    if result is None:
        return False
    parsed = result
    if isinstance(result, str):
        stripped = result.strip()
        try:
            parsed = json.loads(stripped)
        except (ValueError, TypeError):
            parsed = None
            if stripped.startswith("{"):
                # Agno streams dict results with ``str(result)`` (Python
                # repr: single quotes, False/None), not JSON.
                try:
                    parsed = ast.literal_eval(stripped)
                except (ValueError, SyntaxError):
                    parsed = None
            if parsed is None:
                if _PYTHON_REPR_FAILURE.match(stripped):
                    return True
                return stripped.lower().startswith(("error", "exception"))
    if isinstance(parsed, dict):
        if parsed.get("success") is False:
            return True
        return bool(parsed.get("error"))
    return False
