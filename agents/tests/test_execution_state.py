"""Tests for generic execution state helpers."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.agent.execution.state import (
    build_clear_pending_action_update,
    build_session_state,
    load_execution_state,
    merge_session_state_update,
)
from app.agent.execution.types import PendingAction, PendingActionType


@pytest.mark.asyncio
async def test_load_execution_state_merges_run_input_state_with_session_state() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "pending_action": {
                            "type": "clarification",
                            "reason": "need_more_context",
                            "payload": {"question": "Which members joined?"},
                        }
                    }
                }
            }
        )
    )

    execution_state = await load_execution_state(
        agent,
        session_id="thread-123",
        fallback_state={
            "execution_state": {
                "pending_action": {
                    "type": "confirmation",
                    "reason": "missing_members",
                    "payload": {"members": ["Gina"]},
                }
            }
        },
    )

    assert execution_state.pending_action is not None
    assert execution_state.pending_action.type is PendingActionType.CONFIRMATION
    assert execution_state.pending_action.payload == {"members": ["Gina"]}


def test_build_session_state_includes_serialized_execution_state() -> None:
    session_state = build_session_state(
        base_state={"tenant_id": "tenant-123"},
        execution_state_payload={
            "pending_action": PendingAction(
                type=PendingActionType.CONFIRMATION,
                reason="missing_members",
                payload={"members": ["Gina", "Kevin"]},
            )
        },
    )

    assert session_state["tenant_id"] == "tenant-123"
    assert session_state["execution_state"]["pending_action"]["type"] == "confirmation"
    assert session_state["execution_state"]["pending_action"]["payload"] == {
        "members": ["Gina", "Kevin"]
    }


@pytest.mark.asyncio
async def test_load_execution_state_supports_legacy_flat_storage_shape() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "execution_state": {
                    "pending_action": {
                        "type": "confirmation",
                        "reason": "missing_members",
                        "payload": {"members": ["Gina"]},
                    }
                }
            }
        )
    )

    execution_state = await load_execution_state(agent, session_id="thread-123")

    assert execution_state.pending_action is not None
    assert execution_state.pending_action.reason == "missing_members"


def test_build_pending_action_update_payload() -> None:
    from app.agent.execution.state import build_pending_action_update

    update = build_pending_action_update(
        action_type=PendingActionType.CONFIRMATION,
        reason="missing_members",
        payload={"members": ["Gina"]},
    )

    assert update == {
        "execution_state": {
            "pending_action": {
                "type": "confirmation",
                "reason": "missing_members",
                "payload": {"members": ["Gina"]},
            }
        }
    }


def test_build_clear_pending_action_update_payload() -> None:
    assert build_clear_pending_action_update() == {
        "execution_state": {"pending_action": None}
    }


def test_merge_session_state_update_clears_pending_action_without_losing_other_state() -> None:
    session_state = {
        "tenant_id": "tenant-123",
        "member_id": "member-123",
        "execution_state": {
            "pending_action": {
                "type": "confirmation",
                "reason": "missing_members",
                "payload": {"members": ["Gina"]},
            }
        },
        "preferences": {"language": "vi"},
    }

    merged = merge_session_state_update(
        session_state,
        build_clear_pending_action_update(),
    )

    assert merged["tenant_id"] == "tenant-123"
    assert merged["member_id"] == "member-123"
    assert merged["preferences"] == {"language": "vi"}
    assert merged["execution_state"]["pending_action"] is None
