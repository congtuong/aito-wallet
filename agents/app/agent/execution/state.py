"""Helpers for loading and serializing execution state."""

from typing import Any

from agno.agent import Agent

from app.agent.execution.types import ExecutionState, PendingAction, PendingActionType, TaskPlan


async def clear_persisted_pending_action(session_id: str, agno_db: Any) -> bool:
    """Clear persisted pending action for an existing Agno session."""
    from agno.db.base import SessionType

    session = await agno_db.get_session(session_id=session_id, session_type=SessionType.AGENT)
    if not session:
        return False

    session_data = getattr(session, "session_data", None) or {}
    session_state = session_data.get(SESSION_STATE_KEY) if isinstance(session_data, dict) else None
    merged_state = merge_session_state_update(
        session_state if isinstance(session_state, dict) else {},
        build_clear_pending_action_update(),
    )
    session.session_data = {
        **session_data,
        SESSION_STATE_KEY: merged_state,
    }
    await agno_db.upsert_session(session)
    return True

EXECUTION_STATE_KEY = "execution_state"
SESSION_STATE_KEY = "session_state"


def _parse_execution_state(raw_state: dict[str, Any] | None) -> ExecutionState:
    if not raw_state:
        return ExecutionState()

    execution_state = raw_state.get(EXECUTION_STATE_KEY, raw_state)
    if not execution_state:
        return ExecutionState()

    try:
        return ExecutionState.model_validate(execution_state)
    except Exception:
        # Corrupted session data (e.g., old format, bad task_plan) — reset gracefully
        return ExecutionState()


def build_task_plan_update(task_plan: TaskPlan) -> dict[str, Any]:
    """Build a session-state update payload for storing a task plan."""
    return {
        EXECUTION_STATE_KEY: {
            "task_plan": task_plan.model_dump(mode="json")
        }
    }


def build_clear_task_plan_update() -> dict[str, Any]:
    """Build a session-state update payload that clears the task plan."""
    return {EXECUTION_STATE_KEY: {"task_plan": None}}


def _extract_session_state_container(raw_state: dict[str, Any] | None) -> dict[str, Any] | None:
    if not raw_state:
        return None

    nested_session_state = raw_state.get(SESSION_STATE_KEY)
    if isinstance(nested_session_state, dict):
        return nested_session_state

    return raw_state


async def load_execution_state(
    agent: Agent,
    session_id: str | None,
    fallback_state: dict[str, Any] | None = None,
) -> ExecutionState:
    """Load persisted execution state and merge request-provided state on top."""
    persisted_state = ExecutionState()

    if session_id:
        session = await agent.aget_session(session_id=session_id)
        session_data = getattr(session, "session_data", None) if session is not None else None
        persisted_state = _parse_execution_state(_extract_session_state_container(session_data))

    fallback_execution_state = _parse_execution_state(_extract_session_state_container(fallback_state))
    if not persisted_state.is_empty:
        return persisted_state

    return fallback_execution_state


def build_session_state(
    *,
    base_state: dict[str, Any] | None,
    execution_state_payload: dict[str, Any],
) -> dict[str, Any]:
    """Serialize execution state back into session_state for the run."""
    session_state = dict(base_state or {})

    pending_action = execution_state_payload.get("pending_action")
    task_plan = execution_state_payload.get("task_plan")

    execution_state_dict: dict[str, Any] = {}
    if pending_action is not None:
        execution_state_dict["pending_action"] = pending_action.model_dump(mode="json")
    if task_plan is not None:
        execution_state_dict["task_plan"] = task_plan.model_dump(mode="json")

    if execution_state_dict:
        session_state[EXECUTION_STATE_KEY] = execution_state_dict
    else:
        session_state.pop(EXECUTION_STATE_KEY, None)

    return session_state


def build_pending_action_update(
    *,
    action_type: PendingActionType,
    reason: str | None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a session-state update payload for storing a pending action."""
    pending_action = PendingAction(
        type=action_type,
        reason=reason,
        payload=payload or {},
    )
    return {
        EXECUTION_STATE_KEY: {
            "pending_action": pending_action.model_dump(mode="json")
        }
    }


def build_retryable_action_update(
    *,
    reason: str | None,
    payload: dict[str, Any] | None = None,
    attempts: int = 0,
    max_attempts: int = 5,
) -> dict[str, Any]:
    """Build a session-state update payload for a retryable tool recovery plan."""
    pending_action = PendingAction(
        type=PendingActionType.RETRYABLE_TOOL_PLAN,
        reason=reason,
        payload=payload or {},
        attempts=attempts,
        max_attempts=max_attempts,
    )
    return {
        EXECUTION_STATE_KEY: {
            "pending_action": pending_action.model_dump(mode="json")
        }
    }


def build_clear_pending_action_update() -> dict[str, Any]:
    """Build a session-state update payload that clears pending actions."""
    return {EXECUTION_STATE_KEY: {"pending_action": None}}


def merge_session_state_update(
    session_state: dict[str, Any] | None,
    updates: dict[str, Any],
) -> dict[str, Any]:
    """Apply nested session-state updates the same way Agno state tools would."""
    merged = dict(session_state or {})

    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_session_state_update(merged[key], value)
        else:
            merged[key] = value

    return merged
