"""Tests for generic AGUI execution-loop preparation."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from ag_ui.core import RunAgentInput

from agno.models.message import Message

from courtpay_agents.agent.execution.loop import prepare_agent_run, prepare_chat_run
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
async def test_prepare_chat_run_uses_gate_history_for_write_confirmation() -> None:
    """A transport may send only the current turn while gating from app history."""
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(session_data={"session_state": {}})
    )
    current = [Message(role="user", content="xác nhận")]
    gate = [
        Message(role="user", content="tạo bill"),
        Message(
            role="assistant",
            content="Mình sẽ tạo expense 200.000 VND. Bạn xác nhận tạo không?",
        ),
        Message(role="user", content="xác nhận"),
    ]

    prepared, _, _, _ = await prepare_chat_run(
        agent, "thread-123", current, gate_messages=gate
    )

    assert agent._write_confirmed is True
    assert prepared[-1].role == "user"
    assert prepared[-1].content == "xác nhận"
    assert all(message.role != "assistant" for message in prepared)


@pytest.mark.asyncio
async def test_prepare_chat_run_treats_short_co_as_confirmed_write() -> None:
    """The chat log's exact reply "có" must pass the write gate."""
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(session_data={"session_state": {}})
    )
    current = [Message(role="user", content="có")]
    gate = [
        Message(role="user", content="tạo QR cho Thuận Phát"),
        Message(
            role="assistant",
            content=(
                "Thuận Phát Trần Nguyễn đang nợ bạn 130,549 VND. "
                "Bạn xác nhận tạo mã QR thanh toán không?"
            ),
        ),
        Message(role="user", content="có"),
    ]

    await prepare_chat_run(agent, "thread-123", current, gate_messages=gate)

    assert agent._write_confirmed is True


@pytest.mark.asyncio
async def test_write_gate_requires_a_prior_assistant_preview() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(session_data={"session_state": {}})
    )
    base = {
        "threadId": "thread-123",
        "runId": "run-123",
        "state": {"tenant_id": "tenant-123"},
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }
    preview_input = RunAgentInput.model_validate(
        {
            **base,
            "messages": [
                {"id": "m1", "role": "user", "content": "tạo bill 400k chia đều"},
                {
                    "id": "m2",
                    "role": "assistant",
                    "content": "Mình sẽ tạo expense 400.000 VND. Bạn xác nhận tạo không?",
                },
                {"id": "m3", "role": "user", "content": "tạo đi"},
            ],
        }
    )
    await prepare_agent_run(agent, preview_input)
    assert agent._write_confirmed is True

    first_turn = RunAgentInput.model_validate(
        {**base, "messages": [{"id": "m1", "role": "user", "content": "tạo đi"}]}
    )
    await prepare_agent_run(agent, first_turn)
    assert agent._write_confirmed is False

    no_preview = RunAgentInput.model_validate(
        {
            **base,
            "messages": [
                {"id": "m1", "role": "user", "content": "tạo bill"},
                {"id": "m2", "role": "assistant", "content": "Bạn muốn chia cho ai?"},
                {"id": "m3", "role": "user", "content": "xác nhận"},
            ],
        }
    )
    await prepare_agent_run(agent, no_preview)
    assert agent._write_confirmed is False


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
    assert agent._write_confirmed is True


@pytest.mark.asyncio
async def test_write_gate_rejects_accented_negatives_after_preview() -> None:
    base = {
        "threadId": "thread-123",
        "runId": "run-123",
        "state": {"tenant_id": "tenant-123"},
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(session_data={"session_state": {}})
    )

    for reply in ("đừng tạo", "dừng", "ok, không!"):
        run = RunAgentInput.model_validate(
            {
                **base,
                "messages": [
                    {"id": "m1", "role": "user", "content": "tạo bill"},
                    {
                        "id": "m2",
                        "role": "assistant",
                        "content": "Mình sẽ tạo bill 200.000đ. Bạn xác nhận tạo không?",
                    },
                    {"id": "m3", "role": "user", "content": reply},
                ],
            }
        )
        await prepare_agent_run(agent, run)
        assert agent._write_confirmed is False, reply


@pytest.mark.asyncio
async def test_write_gate_stays_blocked_for_retryable_tool_plan_after_ok() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "pending_action": {
                            "type": "retryable_tool_plan",
                            "reason": "timeout",
                            "payload": {
                                "failed_tool": "list_expenses",
                                "failed_args": {},
                            },
                            "attempts": 1,
                            "max_attempts": 5,
                        }
                    }
                }
            }
        )
    )

    prepared = await prepare_agent_run(
        agent,
        _make_run_input(state={"tenant_id": "tenant-123"}, content="ok"),
    )

    assert prepared.execution_state.pending_action is not None
    assert agent._write_confirmed is False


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
    assert "Latest user reply signal: confirmed" in user_message.content
    assert "đồng ý, tạo hoá đơn này" in user_message.content
    assert "[{'type'" not in user_message.content
