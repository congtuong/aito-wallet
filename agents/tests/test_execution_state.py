"""Tests for generic execution state helpers."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from courtpay_agents.agent.execution.state import (
    build_clear_pending_action_update,
    build_session_state,
    clear_persisted_pending_action,
    load_execution_state,
    merge_session_state_update,
)
from courtpay_agents.agent.execution.types import PendingAction, PendingActionType


@pytest.mark.asyncio
async def test_load_execution_state_prefers_persisted_state_over_fallback() -> None:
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
    assert execution_state.pending_action.type is PendingActionType.CLARIFICATION
    assert execution_state.pending_action.payload == {"question": "Which members joined?"}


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
async def test_load_execution_state_uses_fallback_when_persisted_is_empty() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={"session_state": {"execution_state": {"pending_action": None}}}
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
    from courtpay_agents.agent.execution.state import build_pending_action_update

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
                "attempts": 0,
                "max_attempts": 5,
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


def test_merge_session_state_update_clears_nested_pending_action_from_session_state_container() -> None:
    raw_session_data = {
        "session_state": {
            "tenant_id": "tenant-123",
            "preferences": {"language": "vi"},
            "execution_state": {
                "pending_action": {
                    "type": "confirmation",
                    "reason": "missing_members",
                    "payload": {"members": ["Gina"]},
                }
            },
        },
        "other_root_key": "kept",
    }

    merged_session_state = merge_session_state_update(
        raw_session_data["session_state"],
        build_clear_pending_action_update(),
    )

    assert merged_session_state["tenant_id"] == "tenant-123"
    assert merged_session_state["preferences"] == {"language": "vi"}
    assert merged_session_state["execution_state"]["pending_action"] is None
    assert raw_session_data["other_root_key"] == "kept"


@pytest.mark.asyncio
async def test_clear_persisted_pending_action_updates_nested_session_state() -> None:
    session = SimpleNamespace(
        session_data={
            "session_state": {
                "tenant_id": "tenant-123",
                "preferences": {"language": "vi"},
                "execution_state": {
                    "pending_action": {
                        "type": "confirmation",
                        "reason": "missing_members",
                        "payload": {"members": ["Gina"]},
                    }
                },
            },
            "other_root_key": "kept",
        }
    )
    agno_db = Mock()
    agno_db.get_session = AsyncMock(return_value=session)
    agno_db.upsert_session = AsyncMock()

    updated = await clear_persisted_pending_action("thread-123", agno_db)

    assert updated is True
    agno_db.upsert_session.assert_awaited_once_with(session)
    assert session.session_data["session_state"]["tenant_id"] == "tenant-123"
    assert session.session_data["session_state"]["preferences"] == {"language": "vi"}
    assert session.session_data["session_state"]["execution_state"]["pending_action"] is None
    assert session.session_data["other_root_key"] == "kept"



def test_build_retryable_action_update_payload() -> None:
    from courtpay_agents.agent.execution.state import build_retryable_action_update

    update = build_retryable_action_update(
        reason="wrong_transfer_id",
        payload={"failed_tool": "generate_bank_transfer_qr", "next": "list_transfers"},
        attempts=1,
        max_attempts=5,
    )

    assert update == {
        "execution_state": {
            "pending_action": {
                "type": "retryable_tool_plan",
                "reason": "wrong_transfer_id",
                "payload": {"failed_tool": "generate_bank_transfer_qr", "next": "list_transfers"},
                "attempts": 1,
                "max_attempts": 5,
            }
        }
    }


def test_build_retryable_action_update_defaults() -> None:
    from courtpay_agents.agent.execution.state import build_retryable_action_update

    update = build_retryable_action_update(reason="missing_lookup")
    pending = update["execution_state"]["pending_action"]
    assert pending["type"] == "retryable_tool_plan"
    assert pending["payload"] == {}
    assert pending["attempts"] == 0
    assert pending["max_attempts"] == 5


@pytest.mark.asyncio
async def test_load_execution_state_includes_attempts_for_retryable_plan() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "pending_action": {
                            "type": "retryable_tool_plan",
                            "reason": "wrong_transfer_id",
                            "payload": {"next": "list_transfers"},
                            "attempts": 1,
                            "max_attempts": 5,
                        }
                    }
                }
            }
        )
    )

    from courtpay_agents.agent.execution.state import load_execution_state
    from courtpay_agents.agent.execution.types import PendingActionType

    execution_state = await load_execution_state(agent, session_id="thread-123")
    assert execution_state.pending_action is not None
    assert execution_state.pending_action.type is PendingActionType.RETRYABLE_TOOL_PLAN
    assert execution_state.pending_action.attempts == 1
    assert execution_state.pending_action.max_attempts == 5


@pytest.mark.asyncio
async def test_load_execution_state_corrupted_task_plan_returns_empty() -> None:
    """Corrupted session data with bad task_plan should not crash — returns empty state."""
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "task_plan": {
                            "tasks": [
                                {"id": "t1", "description": "x", "status": "completed"},
                                "current_task_index",
                            ],
                            "current_task_index": 1,
                        }
                    }
                }
            }
        )
    )

    execution_state = await load_execution_state(agent, session_id="thread-123")
    assert execution_state.is_empty is True
    assert execution_state.task_plan is None


@pytest.mark.asyncio
async def test_load_execution_state_corrupted_task_plan_returns_empty() -> None:
    """Corrupted session data with bad task_plan should not crash — returns empty state."""
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "task_plan": {
                            "tasks": [
                                {"id": "t1", "description": "x", "status": "completed"},
                                "current_task_index",
                            ],
                            "current_task_index": 1,
                        }
                    }
                }
            }
        )
    )

    execution_state = await load_execution_state(agent, session_id="thread-123")
    assert execution_state.is_empty is True
    assert execution_state.task_plan is None
