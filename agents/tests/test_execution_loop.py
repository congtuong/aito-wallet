"""Tests for generic AGUI execution-loop preparation."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from ag_ui.core import RunAgentInput

from courtpay_agents.agent.execution.loop import prepare_agent_run


def _make_run_input(*, state: dict, content: str = "đồng ý") -> RunAgentInput:
    return RunAgentInput.model_validate(
        {
            "threadId": "thread-123",
            "runId": "run-123",
            "state": state,
            "messages": [
                {"id": "m1", "role": "user", "content": content},
            ],
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
    )


@pytest.mark.asyncio
async def test_prepare_agent_run_appends_pending_action_context() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "pending_action": {
                            "type": "confirmation",
                            "reason": "missing_members",
                            "payload": {"members": ["Gina"]},
                        }
                    }
                }
            }
        )
    )

    prepared = await prepare_agent_run(
        agent,
        _make_run_input(state={"tenant_id": "tenant-123"}),
    )

    assert prepared.execution_state.pending_action is not None
    assert prepared.session_state["tenant_id"] == "tenant-123"
    assert prepared.session_state["execution_state"]["pending_action"]["reason"] == "missing_members"
    assert "Pending execution state" in prepared.messages[-1].content
    assert '"members":["Gina"]' in prepared.messages[-1].content
    assert "Latest user reply signal: confirmed" in prepared.messages[-1].content
    assert "execute the saved plan now" in prepared.messages[-1].content.lower()
    assert "clear execution_state" in prepared.messages[-1].content.lower()


@pytest.mark.asyncio
async def test_prepare_agent_run_treats_standalone_co_as_confirmation() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "pending_action": {
                            "type": "confirmation",
                            "reason": "missing_members",
                            "payload": {"members": ["Gina"]},
                        }
                    }
                }
            }
        )
    )

    prepared = await prepare_agent_run(
        agent,
        _make_run_input(state={"tenant_id": "tenant-123"}, content="có"),
    )

    assert "Latest user reply signal: confirmed" in prepared.messages[-1].content
    assert "execute the saved plan now" in prepared.messages[-1].content.lower()


@pytest.mark.asyncio
async def test_prepare_agent_run_appends_cancel_guidance_for_rejection() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "pending_action": {
                            "type": "confirmation",
                            "reason": "missing_members",
                            "payload": {"members": ["Gina"]},
                        }
                    }
                }
            }
        )
    )

    prepared = await prepare_agent_run(
        agent,
        _make_run_input(state={"tenant_id": "tenant-123"}, content="không"),
    )

    assert "Latest user reply signal: rejected" in prepared.messages[-1].content
    assert "cancel the pending plan" in prepared.messages[-1].content.lower()
    assert "clear execution_state" in prepared.messages[-1].content.lower()


@pytest.mark.asyncio
async def test_prepare_agent_run_keeps_pending_state_for_ambiguous_reply() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "pending_action": {
                            "type": "confirmation",
                            "reason": "missing_members",
                            "payload": {"members": ["Gina"]},
                        }
                    }
                }
            }
        )
    )

    prepared = await prepare_agent_run(
        agent,
        _make_run_input(state={"tenant_id": "tenant-123"}, content="chờ chút"),
    )

    assert "Latest user reply signal: unclear" in prepared.messages[-1].content
    assert "keep the pending execution_state unchanged" in prepared.messages[-1].content.lower()
    assert prepared.session_state["execution_state"]["pending_action"]["reason"] == "missing_members"


@pytest.mark.asyncio
async def test_prepare_agent_run_does_not_treat_phrase_with_co_as_confirmation() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "pending_action": {
                            "type": "confirmation",
                            "reason": "missing_members",
                            "payload": {"members": ["Gina"]},
                        }
                    }
                }
            }
        )
    )

    prepared = await prepare_agent_run(
        agent,
        _make_run_input(state={"tenant_id": "tenant-123"}, content="tôi có câu hỏi khác"),
    )

    assert "Latest user reply signal: unclear" in prepared.messages[-1].content



@pytest.mark.asyncio
async def test_prepare_agent_run_retryable_plan_hint() -> None:
    """Retryable tool plan should produce explicit recovery runtime hint."""
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "pending_action": {
                            "type": "retryable_tool_plan",
                            "reason": "wrong_transfer_id",
                            "payload": {"failed_tool": "generate_bank_transfer_qr", "next": "list_transfers"},
                            "attempts": 1,
                            "max_attempts": 2,
                        }
                    }
                }
            }
        )
    )

    prepared = await prepare_agent_run(
        agent,
        _make_run_input(state={"tenant_id": "tenant-123"}, content="tiếp tục"),
    )

    assert prepared.execution_state.pending_action is not None
    assert prepared.execution_state.pending_action.type.value == "retryable_tool_plan"
    last_msg = prepared.messages[-1].content
    assert "retryable recovery plan is active" in last_msg.lower()
    assert "do not repeat the identical failed tool call unchanged" in last_msg.lower()
    assert "prefer the alternate lookup or correction flow" in last_msg.lower()
    assert "ask the user only if" in last_msg.lower()
