"""End-to-end multi-turn tests for execution-state continuity."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from ag_ui.core import RunAgentInput

from courtpay_agents.agent.execution.loop import prepare_agent_run
from courtpay_agents.agent.execution.state import (
    build_clear_pending_action_update,
    build_pending_action_update,
    merge_session_state_update,
)
from courtpay_agents.agent.execution.types import PendingActionType


def _make_run_input(content: str, state: dict | None = None) -> RunAgentInput:
    return RunAgentInput.model_validate(
        {
            "threadId": "thread-123",
            "runId": "run-123",
            "state": state or {"tenant_id": "tenant-123"},
            "messages": [{"id": "m1", "role": "user", "content": content}],
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
    )


@pytest.mark.asyncio
async def test_execution_state_survives_confirm_resume_then_clears() -> None:
    session_state_store: dict = {"tenant_id": "tenant-123"}

    agent = Mock()
    agent.aget_session = AsyncMock(
        side_effect=lambda session_id=None: SimpleNamespace(
            session_data={"session_state": session_state_store.copy()}
        )
    )

    # Turn 1: system stores a pending confirmation request.
    session_state_store = merge_session_state_update(
        session_state_store,
        build_pending_action_update(
            action_type=PendingActionType.CONFIRMATION,
            reason="missing_members",
            payload={
                "members": ["Gina"],
                "draft": {"title": "Saturday session"},
            },
        ),
    )

    # Turn 2: user confirms, so the prepared context should include resume guidance.
    resumed = await prepare_agent_run(agent, _make_run_input("đồng ý"))

    assert resumed.execution_state.pending_action is not None
    assert resumed.execution_state.pending_action.reason == "missing_members"
    resumed_content = resumed.messages[-1].content
    assert "Pending execution state" in resumed_content
    assert '"members":["Gina"]' in resumed_content
    assert "Latest user reply signal" not in resumed_content
    assert "execute the saved plan now" not in resumed_content.lower()

    # Turn 3: after the agent completes, execution_state is cleared.
    session_state_store = merge_session_state_update(
        session_state_store,
        build_clear_pending_action_update(),
    )
    cleared = await prepare_agent_run(agent, _make_run_input("xong chưa?"))

    assert cleared.execution_state.pending_action is None
    assert "Pending execution state" not in cleared.messages[-1].content


@pytest.mark.asyncio
async def test_mock_conversation_missing_member_approval_flow() -> None:
    """Simulate a realistic cash-out conversation with missing-member approval."""
    session_state_store: dict = {"tenant_id": "tenant-123"}

    agent = Mock()
    agent.aget_session = AsyncMock(
        side_effect=lambda session_id=None: SimpleNamespace(
            session_data={"session_state": session_state_store.copy()}
        )
    )

    # Turn 1: agent detected missing members while drafting a real session cash-out.
    pending_update = build_pending_action_update(
        action_type=PendingActionType.CONFIRMATION,
        reason="missing_members",
        payload={
            "members": ["Gina", "Kevin"],
            "draft": {
                "title": "Saturday badminton session",
                "category": "booking",
                "line_items": [
                    {
                        "description": "Court",
                        "quantity": 2,
                        "unit_price": 180000,
                        "participant_names": ["Alice", "Bob", "Gina", "Kevin"],
                    },
                    {
                        "description": "Shuttles",
                        "quantity": 3,
                        "unit_price": 95000,
                        "participant_names": ["Alice", "Bob"],
                    },
                ],
            },
        },
    )
    session_state_store = merge_session_state_update(session_state_store, pending_update)

    # Turn 2: user approves creating the missing members.
    resumed = await prepare_agent_run(
        agent,
        _make_run_input("đồng ý, tạo giúp mình rồi tiếp tục"),
    )

    assert resumed.execution_state.pending_action is not None
    assert resumed.execution_state.pending_action.payload["members"] == ["Gina", "Kevin"]
    resumed_content = resumed.messages[-1].content.lower()
    assert "pending execution state" in resumed_content
    assert "latest user reply signal" not in resumed_content
    assert "execute the saved plan now" not in resumed_content
    assert "saturday badminton session" in resumed_content
    assert '"members":["gina","kevin"]' in resumed_content

    # Turn 3: once creation/execution succeeds, the state should be cleared.
    session_state_store = merge_session_state_update(
        session_state_store,
        build_clear_pending_action_update(),
    )
    follow_up = await prepare_agent_run(agent, _make_run_input("xong rồi chứ?"))

    assert follow_up.execution_state.pending_action is None
    assert "pending execution state" not in follow_up.messages[-1].content.lower()


@pytest.mark.asyncio
async def test_pending_confirmation_refusal_is_not_rendered_as_consent() -> None:
    """A refusal must reach the model as neutral pending context, never as consent."""
    session_state_store: dict = {"tenant_id": "tenant-123"}

    agent = Mock()
    agent.aget_session = AsyncMock(
        side_effect=lambda session_id=None: SimpleNamespace(
            session_data={"session_state": session_state_store.copy()}
        )
    )

    session_state_store = merge_session_state_update(
        session_state_store,
        build_pending_action_update(
            action_type=PendingActionType.CONFIRMATION,
            reason="missing_members",
            payload={"members": ["Gina"]},
        ),
    )

    refused = await prepare_agent_run(agent, _make_run_input("chưa đồng ý"))

    content = refused.messages[-1].content
    assert "Pending execution state" in content
    assert "chưa đồng ý" in content
    assert '"members":["Gina"]' in content
    assert "Latest user reply signal" not in content
    assert "execute the saved plan now" not in content.lower()
    assert "confirmed" not in content.lower()
    assert "rejected" not in content.lower()
    assert refused.execution_state.pending_action is not None


@pytest.mark.asyncio
async def test_prepare_agent_run_does_not_treat_old_confirmation_as_new_pending_prompt() -> None:
    """After a user confirms once, a later normal question should not re-open confirmation flow."""
    session_state_store: dict = {"tenant_id": "tenant-123"}

    agent = Mock()
    agent.aget_session = AsyncMock(
        side_effect=lambda session_id=None: SimpleNamespace(
            session_data={"session_state": session_state_store.copy()}
        )
    )

    session_state_store = merge_session_state_update(
        session_state_store,
        build_pending_action_update(
            action_type=PendingActionType.CONFIRMATION,
            reason="missing_members",
            payload={"members": ["Gina"]},
        ),
    )

    resumed = await prepare_agent_run(agent, _make_run_input("đồng ý"))
    assert "pending execution state" in resumed.messages[-1].content.lower()
    assert "latest user reply signal" not in resumed.messages[-1].content.lower()

    session_state_store = merge_session_state_update(
        session_state_store,
        build_clear_pending_action_update(),
    )
    normal_follow_up = await prepare_agent_run(agent, _make_run_input("hôm nay tôi có bao nhiêu tiền?"))

    assert normal_follow_up.execution_state.pending_action is None
    assert "pending execution state" not in normal_follow_up.messages[-1].content.lower()
    assert "latest user reply signal" not in normal_follow_up.messages[-1].content.lower()
