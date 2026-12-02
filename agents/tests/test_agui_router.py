"""Tests for AGUI router execution integration."""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from ag_ui.core import EventType, RunAgentInput

from courtpay_agents.agent.agui.router import (
    append_context_to_messages,
    run_agent,
)
from courtpay_agents.agent.agui.utils import convert_agui_messages_to_agno_messages


def _make_run_input() -> RunAgentInput:
    return RunAgentInput.model_validate(
        {
            "threadId": "thread-123",
            "runId": "run-123",
            "state": {"tenant_id": "tenant-123"},
            "messages": [
                {"id": "m1", "role": "user", "content": "Xin chào"},
            ],
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
    )


@pytest.mark.asyncio
async def test_run_agent_passes_prepared_session_state_to_agno() -> None:
    agent = Mock()
    agent.arun = Mock(return_value=object())

    prepared_run = Mock(
        messages=_make_run_input().messages,
        session_state={
            "tenant_id": "tenant-123",
            "execution_state": {
                "pending_action": {"type": "confirmation", "reason": "missing_members"}
            },
        },
    )

    async def fake_stream(*args, **kwargs):
        yield Mock(type=EventType.RUN_FINISHED)

    with patch("courtpay_agents.agent.agui.router.prepare_agent_run", AsyncMock(return_value=prepared_run)), \
         patch("courtpay_agents.agent.agui.router.async_stream_agno_response_as_agui_events", fake_stream):
        events = [event async for event in run_agent(agent, _make_run_input())]

    assert events[0].type == EventType.RUN_STARTED
    agent.arun.assert_called_once()
    assert agent.arun.call_args.kwargs["session_state"] == prepared_run.session_state


_IMAGE_PART = {
    "type": "image",
    "source": {"type": "data", "value": "aGk=", "mimeType": "image/png"},
}


def test_context_keeps_the_image_of_the_last_user_message() -> None:
    """Appending context must add a text part, not replace the part list."""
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
                        {"type": "text", "text": "tạo hoá đơn này"},
                    ],
                }
            ],
            "tools": [],
            "context": [{"description": "page", "value": "finance"}],
            "forwardedProps": {},
        }
    )

    updated = append_context_to_messages(run_input.messages, run_input.context)
    converted = convert_agui_messages_to_agno_messages(updated)
    user_message = converted[-1]

    assert user_message.images is not None
    assert len(user_message.images) == 1
    assert "tạo hoá đơn này" in user_message.content
    assert "Context:" in user_message.content
    assert "finance" in user_message.content
    assert "[{'type'" not in user_message.content
