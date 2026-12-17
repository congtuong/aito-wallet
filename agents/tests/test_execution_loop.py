"""Tests for generic AGUI execution-loop preparation."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from ag_ui.core import RunAgentInput

from courtpay_agents.agent.execution.loop import prepare_agent_run
from courtpay_agents.agent.agui.utils import convert_agui_messages_to_agno_messages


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
    pending_content = prepared.messages[-1].content
    assert "Pending execution state" in pending_content
    assert '"members":["Gina"]' in pending_content
    assert "Latest user reply signal" not in pending_content
    assert "Runtime guidance" not in pending_content


@pytest.mark.asyncio
async def test_prepare_agent_run_does_not_treat_refusal_as_confirmation() -> None:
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
        _make_run_input(state={"tenant_id": "tenant-123"}, content="chưa đồng ý"),
    )

    content = prepared.messages[-1].content
    assert "Pending execution state" in content
    assert "chưa đồng ý" in content
    assert "Latest user reply signal" not in content
    assert "Runtime guidance" not in content
    assert "confirmed" not in content.lower()
    assert "rejected" not in content.lower()
    assert "execute the saved plan now" not in content.lower()
    assert prepared.execution_state.pending_action is not None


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

    content = prepared.messages[-1].content
    assert "Pending execution state" in content
    assert '"members":["Gina"]' in content
    assert "Latest user reply signal" not in content
    assert prepared.session_state["execution_state"]["pending_action"]["reason"] == "missing_members"


@pytest.mark.asyncio
async def test_prepare_agent_run_retryable_plan_context_is_neutral() -> None:
    """Retryable tool plan is passed as pending context without runtime directives."""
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
    assert "Pending execution state" in last_msg
    assert '"failed_tool":"generate_bank_transfer_qr"' in last_msg
    assert '"next":"list_transfers"' in last_msg
    assert "Runtime guidance" not in last_msg
    assert "retryable recovery plan is active" not in last_msg.lower()


_IMAGE_PART = {
    "type": "image",
    "source": {"type": "data", "value": "aGk=", "mimeType": "image/png"},
}


@pytest.mark.asyncio
async def test_pending_action_keeps_the_image_of_the_reply() -> None:
    """Appending pending state must not replace a multi-part message.

    The suffix used to be f-stringed over ``message.content``: a text+image
    reply became the repr of the part list, so the model received no image.
    """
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
    run_input = RunAgentInput.model_validate(
        {
            "threadId": "thread-123",
            "runId": "run-123",
            "state": {"tenant_id": "tenant-123"},
            "messages": [
                {
                    "id": "m1",
                    "role": "user",
                    "content": [
                        _IMAGE_PART,
                        {"type": "text", "text": "đồng ý, tạo hoá đơn này"},
                    ],
                }
            ],
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
    )

    prepared = await prepare_agent_run(agent, run_input)
    converted = convert_agui_messages_to_agno_messages(prepared.messages)
    user_message = converted[-1]

    assert user_message.images is not None
    assert len(user_message.images) == 1
    assert user_message.images[0].mime_type == "image/png"
    assert "Pending execution state" in user_message.content
    assert "Latest user reply signal" not in user_message.content
    assert "đồng ý, tạo hoá đơn này" in user_message.content
    assert "[{'type'" not in user_message.content
