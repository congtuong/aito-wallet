"""Generic preparation helpers for AGUI agent execution."""

from dataclasses import dataclass
from typing import Any

from ag_ui.core import RunAgentInput
from ag_ui.core.types import Message as AGUIMessage
from agno.agent import Agent

from app.agent.execution.state import build_session_state, load_execution_state
from app.agent.execution.types import ExecutionState, TaskPlan
from app.agent.execution.planner import generate_task_plan, should_generate_task_plan


async def _inject_memory_context(
    agent: Agent,
    user_intent: str,
    session_state: dict[str, Any],
) -> None:
    """Retrieve and inject CortexMem context into session_state and agent instructions."""
    memory_manager = _get_memory_manager(agent)
    if not memory_manager or not user_intent:
        _clear_memory_instruction(agent)
        return

    member_id = _get_member_id(agent)
    tenant_id = _get_tenant_id(agent)
    if not member_id or not tenant_id:
        _clear_memory_instruction(agent)
        return

    try:
        personalized = await memory_manager.retrieve(
            query=user_intent, member_id=member_id, tenant_id=tenant_id, query_type="semantic", k=3
        )
        similar = await memory_manager.retrieve(
            query=user_intent, member_id=member_id, tenant_id=tenant_id, query_type="episodic", k=3
        )
        skills = await memory_manager.retrieve(
            query=user_intent, member_id=member_id, tenant_id=tenant_id, query_type="skill", k=2
        )
        session_state["cortexmem_context"] = {
            "personalized_facts": [r["content"] for r in personalized],
            "similar_episodes": [r["content"] for r in similar],
            "relevant_skills": [r["content"] for r in skills],
        }
        _apply_memory_instruction(agent, session_state["cortexmem_context"])
    except Exception:
        _clear_memory_instruction(agent)


def _apply_memory_instruction(agent: Agent, ctx: dict[str, Any]) -> None:
    """Build and inject memory context into agent instructions."""
    parts: list[str] = []
    facts = ctx.get("personalized_facts") or []
    if facts:
        parts.append("NGƯỜI DÙNG CỦA BẠN:\n" + "\n".join(f"- {f}" for f in facts[:3]))
    episodes = ctx.get("similar_episodes") or []
    if episodes:
        parts.append("TÌNH HUỐNG TƯƠNG TỰ TRƯỚC ĐÂY:\n" + "\n".join(f"- {e}" for e in episodes[:3]))
    skill_list = ctx.get("relevant_skills") or []
    if skill_list:
        parts.append("KỸ NĂNG CÓ SẴN:\n" + "\n".join(f"- {s}" for s in skill_list[:2]))
    if not parts:
        _clear_memory_instruction(agent)
        return

    instruction = "\n\n".join(parts)
    base = getattr(agent, "_base_instructions", None)
    if base is None:
        base = list(getattr(agent, "instructions", []) or [])
        agent._base_instructions = base  # type: ignore[attr-defined]
    agent.instructions = [*base, instruction]


def _clear_memory_instruction(agent: Agent) -> None:
    """Reset instructions to base set."""
    base = getattr(agent, "_base_instructions", None)
    if base is not None:
        try:
            agent.instructions = list(base)
        except Exception:
            pass


def _get_memory_manager(agent: Agent) -> Any:
    ctx = getattr(agent, "context", None) or {}
    return ctx.get("memory_manager")


def _get_member_id(agent: Agent) -> str:
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("member_id", ""))


def _get_tenant_id(agent: Agent) -> str:
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("tenant_id", ""))


@dataclass(slots=True)
class PreparedAgentRun:
    """Prepared input for a resumable Agno agent run."""

    messages: list[AGUIMessage]
    session_state: dict[str, Any]
    execution_state: ExecutionState
    task_plan: TaskPlan | None = None


async def _prepare_run_core(
    agent: Agent,
    session_id: str,
    messages: list[Any],
    base_state: dict[str, Any] | None = None,
) -> tuple[list[Any], dict[str, Any], ExecutionState, TaskPlan | None]:
    """Core preparation logic shared by AGUI and chat routes.

    Returns:
        Tuple of (prepared_messages, session_state, execution_state, task_plan)
    """
    base_state = _coerce_state_dict(base_state)
    execution_state = await load_execution_state(
        agent,
        session_id=session_id,
        fallback_state=base_state,
    )

    # Code-enforced task planning: generate plan if none active
    user_intent = _get_latest_user_intent(messages)
    task_plan = execution_state.task_plan
    if should_generate_task_plan(execution_state):
        if user_intent:
            task_plan = await generate_task_plan(agent, user_intent)
            if task_plan is not None:
                execution_state.task_plan = task_plan

    prepared_messages = _append_execution_state_to_messages(
        messages, execution_state
    )
    session_state = build_session_state(
        base_state=base_state,
        execution_state_payload={
            "pending_action": execution_state.pending_action,
            "task_plan": task_plan,
        },
    )

    await _inject_memory_context(agent, user_intent, session_state)

    return prepared_messages, session_state, execution_state, task_plan


async def prepare_agent_run(agent: Agent, run_input: RunAgentInput) -> PreparedAgentRun:
    """Prepare messages and session state for a generic AGUI agent run."""
    messages, session_state, execution_state, task_plan = await _prepare_run_core(
        agent=agent,
        session_id=run_input.thread_id,
        messages=run_input.messages or [],
        base_state=run_input.state,
    )

    return PreparedAgentRun(
        messages=messages,
        session_state=session_state,
        execution_state=execution_state,
        task_plan=task_plan,
    )


async def prepare_chat_run(
    agent: Agent,
    session_id: str,
    messages: list[Any],
) -> tuple[list[Any], dict[str, Any], ExecutionState, TaskPlan | None]:
    """Prepare messages and session state for chat/Telegram agent runs.

    Same task-planning logic as AGUI but without RunAgentInput dependency.
    """
    return await _prepare_run_core(
        agent=agent,
        session_id=session_id,
        messages=messages,
        base_state=None,
    )


def _coerce_state_dict(state: Any) -> dict[str, Any]:
    if isinstance(state, dict):
        return state
    if state is None:
        return {}
    if hasattr(state, "model_dump"):
        return state.model_dump()
    return {
        key: value
        for key, value in vars(state).items()
        if not key.startswith("_")
    }


def _get_latest_user_intent(messages: list[AGUIMessage]) -> str:
    for message in reversed(messages):
        if message.role == "user":
            return str(message.content).strip()
    return ""


def _append_execution_state_to_messages(
    messages: list[Any],
    execution_state: ExecutionState,
) -> list[Any]:
    if execution_state.is_empty or not messages:
        return messages

    pending_action = execution_state.pending_action
    if pending_action is None:
        return messages

    reply_signal = _detect_reply_signal(messages)
    if reply_signal is None:
        return messages

    result_messages = []
    state_summary = execution_state.model_dump_json()
    appended = False
    action_hint = _build_action_hint(reply_signal, pending_action.type.value)

    for index in range(len(messages) - 1, -1, -1):
        message = messages[index]
        if message.role == "user" and not appended:
            result_messages.append(
                message.model_copy(
                    update={
                        "content": (
                            f"{message.content}\n\n"
                            "Pending execution state:\n"
                            f"{state_summary}\n\n"
                            f"Latest user reply signal: {reply_signal}\n"
                            f"Runtime guidance: {action_hint}"
                        )
                    }
                )
            )
            appended = True
        else:
            result_messages.append(message)

    return list(reversed(result_messages))


def _detect_reply_signal(messages: list[AGUIMessage]) -> str | None:
    for message in reversed(messages):
        if message.role != "user":
            continue

        normalized = str(message.content).strip().lower()
        if _contains_any(
            normalized,
            ["yes", "okay", "đồng ý", "dong y", "vâng", "co", "có", "tiếp tục", "tạo giúp"],
        ):
            return "confirmed"
        if _contains_any(
            normalized,
            ["no", "không", "khong", "hủy", "huy", "stop", "cancel", "khỏi"],
        ):
            return "rejected"
        return "unclear"

    return None


def _contains_any(content: str, phrases: list[str]) -> bool:
    normalized_words = content.replace(",", " ").replace(".", " ").split()
    normalized_word_set = set(normalized_words)

    for phrase in phrases:
        if " " in phrase:
            if phrase in content:
                return True
            continue

        if phrase in {"co", "có"}:
            if len(normalized_words) == 1 and normalized_words[0] == phrase:
                return True
            continue

        if phrase in normalized_word_set:
            return True

    return False


def _build_action_hint(reply_signal: str, pending_action_type: str) -> str:
    if pending_action_type == "confirmation":
        if reply_signal == "confirmed":
            return (
                "The user confirmed the pending action in this turn. Execute the saved plan now. "
                "Do not ask for the same confirmation again. Clear execution_state as soon as the "
                "confirmed step is finished."
            )

        if reply_signal == "rejected":
            return (
                "The user rejected the pending action. Cancel the pending plan, explain the "
                "cancellation briefly, and clear execution_state."
            )

        return (
            "The latest reply is ambiguous. Ask a short clarification question, keep the pending "
            "execution_state unchanged, and do not execute mutations yet."
        )

    if pending_action_type == "retryable_tool_plan":
        return (
            "A retryable recovery plan is active. Continue the bounded recovery plan now. "
            "Do not repeat the identical failed tool call unchanged. "
            "Prefer the alternate lookup or correction flow recorded in the state. "
            "Ask the user only if the saved plan says more input is required or attempts are exhausted."
        )

    return (
        "A non-confirmation pending action is active. Use the saved execution_state for context, "
        "but do not reinterpret this turn as a fresh yes/no confirmation unless the pending action "
        "explicitly requires that flow."
    )
