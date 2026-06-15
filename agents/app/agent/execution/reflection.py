"""Post-run reflection for Hermes-style learning.

Async post-hook that analyzes tool call patterns, records failures/recoveries,
and stores structured reflections in agent session state.
"""

import json
import uuid
from typing import Any

from app.agent.execution.types import PendingActionType
from app.agent.memory.setup import get_llm_extractor, get_profile_store
from app.agent.evolution.tracer import TraceLogger
from app.database import async_session_maker


def _extract_user_intent(messages: list[Any] | None) -> str:
    """Extract the latest user intent from message history."""
    if not messages:
        return ""
    for message in reversed(messages):
        if getattr(message, "role", None) == "user":
            content = getattr(message, "content", None)
            if content:
                return str(content).strip()
    return ""


def _is_tool_success(result: str | None) -> bool:
    """Parse tool result string/dict for success flag."""
    if not result:
        return True
    if isinstance(result, dict):
        return result.get("success") is not False
    try:
        parsed = json.loads(result)
        return parsed.get("success") is not False
    except (json.JSONDecodeError, TypeError):
        return True


def _extract_error_hint(result: str | None) -> str | None:
    """Extract error message from tool result."""
    if not result:
        return None
    if isinstance(result, dict):
        return result.get("message") or result.get("error")
    try:
        parsed = json.loads(result)
        return parsed.get("message") or parsed.get("error")
    except (json.JSONDecodeError, TypeError):
        return result[:200] if result else None


def _summarize_tool_calls(tools: list[Any] | None) -> list[dict[str, Any]]:
    """Summarize tool executions for reflection."""
    if not tools:
        return []

    summary = []
    for tool in tools:
        tool_name = getattr(tool, "tool_name", None) or "unknown"
        tool_args = getattr(tool, "tool_args", None) or {}
        result = getattr(tool, "result", None)
        has_error = getattr(tool, "tool_call_error", False) is True

        success = not has_error and _is_tool_success(result)
        summary.append({
            "name": tool_name,
            "args": tool_args,
            "success": success,
            "error_hint": None if success else _extract_error_hint(result),
        })
    return summary


def _count_recovery_attempts(session_state: dict[str, Any] | None) -> int:
    """Count recovery attempts from session state."""
    if not session_state:
        return 0
    execution_state = session_state.get("execution_state", {})
    pending = execution_state.get("pending_action")
    if pending and pending.get("type") == PendingActionType.RETRYABLE_TOOL_PLAN.value:
        return pending.get("attempts", 0)
    return 0


def _build_reflection_record(
    run_output: Any,
    tool_summary: list[dict[str, Any]],
    recovery_attempts: int,
) -> dict[str, Any]:
    """Build a structured reflection record."""
    failures = [t for t in tool_summary if not t["success"]]
    success = len(failures) == 0

    return {
        "run_id": getattr(run_output, "run_id", None),
        "session_id": getattr(run_output, "session_id", None),
        "user_intent": _extract_user_intent(getattr(run_output, "messages", None)),
        "tools_called": tool_summary,
        "success": success,
        "failures": [
            {"tool": f["name"], "reason": f["error_hint"]} for f in failures
        ],
        "recovery_attempts": recovery_attempts,
        "skill_suggestion": None,
        "created_at": None,  # Let caller set if needed
    }


async def reflect_on_run(
    run_output: Any,
    agent=None,
    session=None,
    **kwargs: Any,
) -> None:
    """Post-hook: reflect on completed run and store learnings.

    Signature accepts filtered args from Agno's aexecute_post_hooks.
    Only `run_output` and `agent` are required.
    """
    if agent is None:
        return

    if not hasattr(agent, "session_state") or agent.session_state is None:
        agent.session_state = {}

    tool_summary = _summarize_tool_calls(getattr(run_output, "tools", None))
    recovery_attempts = _count_recovery_attempts(getattr(run_output, "session_state", None))

    reflection = _build_reflection_record(run_output, tool_summary, recovery_attempts)

    # Append to execution_state.reflections list
    if "execution_state" not in agent.session_state:
        agent.session_state["execution_state"] = {}

    if "reflections" not in agent.session_state["execution_state"]:
        agent.session_state["execution_state"]["reflections"] = []

    agent.session_state["execution_state"]["reflections"].append(reflection)

    # Ingest into CortexMem
    memory_manager = _get_memory_manager(agent)
    if memory_manager:
        member_id = _get_member_id(agent)
        tenant_id = _get_tenant_id(agent)
        session_id = str(getattr(run_output, "session_id", "") or "")
        reflection["session_id"] = session_id
        reflection["final_response"] = _extract_final_response(run_output)

        llm_extractor = get_llm_extractor()
        llm_extract = None
        if llm_extractor is not None:
            llm_extract = llm_extractor.extract_semantic

        try:
            await memory_manager.ingest(
                reflection, member_id=member_id, tenant_id=tenant_id, llm_extract=llm_extract
            )
        except Exception:
            pass  # Don't fail the run if memory ingestion fails

        # Ghost memory: failure followed by recovery
        failures = [t for t in tool_summary if not t["success"]]
        if failures and recovery_attempts > 0:
            success_tools = [t for t in tool_summary if t["success"]]
            try:
                await memory_manager.ingest_ghost(
                    session_id=session_id,
                    member_id=member_id,
                    tenant_id=tenant_id,
                    failure_tool=failures[0],
                    recovery_tools=success_tools[-3:] if success_tools else [],
                    ghost_type="retry",
                )
            except Exception:
                pass

    # Write back to UserSkillProfile: bump counters for successful cash-out creations
    # so the agent learns frequent participants / categories / payers over time.
    await _write_back_profile(agent, tool_summary)

    # Log execution trace for self-evolution analysis
    try:
        tid = _resolve_uuid(_get_tenant_id(agent))
        mid = _resolve_uuid(_get_member_id(agent))
        if session is not None:
            tracer = TraceLogger()
            await tracer.log(
                session,
                tenant_id=tid,
                member_id=mid,
                session_id=str(getattr(run_output, "session_id", "") or ""),
                user_intent=reflection.get("user_intent"),
                tools_called=reflection.get("tools_called"),
                final_response=_extract_final_response(run_output),
                success=reflection.get("success"),
                reflection=reflection,
            )
        else:
            async with async_session_maker() as db_session:
                tracer = TraceLogger()
                await tracer.log(
                    db_session,
                    tenant_id=tid,
                    member_id=mid,
                    session_id=str(getattr(run_output, "session_id", "") or ""),
                    user_intent=reflection.get("user_intent"),
                    tools_called=reflection.get("tools_called"),
                    final_response=_extract_final_response(run_output),
                    success=reflection.get("success"),
                    reflection=reflection,
                )
    except Exception:
        pass


def _get_memory_manager(agent: Any) -> Any:
    """Get memory_manager from agent context."""
    ctx = getattr(agent, "context", None) or {}
    return ctx.get("memory_manager")


def _get_member_id(agent: Any) -> str:
    """Extract member_id from agent session_state."""
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("member_id", ""))


def _get_tenant_id(agent: Any) -> str:
    """Extract tenant_id from agent session_state."""
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("tenant_id", ""))


def _resolve_uuid(val: Any) -> uuid.UUID | str:
    """Normalize value to UUID if possible, else keep as string."""
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(val)
    except (ValueError, TypeError):
        return str(val)


def _extract_final_response(run_output: Any) -> str:
    """Extract final assistant message from run output."""
    messages = getattr(run_output, "messages", None)
    if not messages:
        return ""
    for message in reversed(messages):
        if getattr(message, "role", None) == "assistant":
            content = getattr(message, "content", None)
            if content:
                return str(content).strip()
    return ""


# Tools that represent a successful cash-out creation. Args are scanned for
# the fields we want to count (paid_by, participants, category).
_PROFILE_LEARN_TOOLS = {
    "create_expense",
    "create_multi_line_expense",
    "validate_cash_out",  # also count — user has decided these are real names
}


async def _write_back_profile(agent: Any, tool_summary: list[dict[str, Any]]) -> None:
    """Bump per-user profile counters for successful cash-out tool calls.

    Scoped to write only the safe counters (no PII, no financial amounts).
    Failures are swallowed — profile learning must never break the run.

    Profile is keyed by authenticated user_id (not member_id).
    """
    profile_store = _get_profile_store(agent)
    if profile_store is None:
        return
    user_id = _get_user_id(agent)
    if not user_id:
        return

    for call in tool_summary:
        if not call.get("success"):
            continue
        if call.get("name") not in _PROFILE_LEARN_TOOLS:
            continue
        args = call.get("args") or {}
        try:
            paid_by = args.get("paid_by_name")
            if isinstance(paid_by, str) and paid_by:
                await profile_store.increment_counter(
                    user_id, "common_participants", paid_by, by=1
                )
            category = args.get("category")
            if isinstance(category, str) and category:
                await profile_store.increment_counter(
                    user_id, "common_categories", category, by=1
                )
            participants = args.get("participant_names")
            if isinstance(participants, list):
                for p in participants:
                    if isinstance(p, str) and p:
                        await profile_store.increment_counter(
                            user_id, "common_participants", p, by=1
                        )
        except Exception:
            # Profile learning is best-effort. Never fail the run.
            continue


def _get_user_id(agent: Any) -> str:
    """Get authenticated user_id from agent context or session_state."""
    ctx = getattr(agent, "context", None) or {}
    user_id = ctx.get("user_id")
    if user_id:
        return str(user_id)
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("user_id", ""))


def _get_profile_store(agent: Any) -> Any:
    """Get profile_store from agent context (Hermes USER.md analog)."""
    ctx = getattr(agent, "context", None) or {}
    return ctx.get("profile_store")
