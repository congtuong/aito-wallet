"""Generic preparation helpers for AGUI agent execution."""

from dataclasses import dataclass
from typing import Any

from ag_ui.core import RunAgentInput
from ag_ui.core.types import Message as AGUIMessage
from agno.agent import Agent

from app.agent.execution.state import build_session_state, load_execution_state
from app.agent.execution.types import ExecutionState


@dataclass(slots=True)
class PreparedAgentRun:
    """Prepared input for a resumable Agno agent run."""

    messages: list[AGUIMessage]
    session_state: dict[str, Any]
    execution_state: ExecutionState


async def prepare_agent_run(agent: Agent, run_input: RunAgentInput) -> PreparedAgentRun:
    """Prepare messages and session state for a generic AGUI agent run."""
    base_state = _coerce_state_dict(run_input.state)
    execution_state = await load_execution_state(
        agent,
        session_id=run_input.thread_id,
        fallback_state=base_state,
    )
    messages = _append_execution_state_to_messages(run_input.messages or [], execution_state)
    session_state = build_session_state(
        base_state=base_state,
        execution_state_payload={"pending_action": execution_state.pending_action},
    )

    return PreparedAgentRun(
        messages=messages,
        session_state=session_state,
        execution_state=execution_state,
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


def _append_execution_state_to_messages(
    messages: list[AGUIMessage],
    execution_state: ExecutionState,
) -> list[AGUIMessage]:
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
