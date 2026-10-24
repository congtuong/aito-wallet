"""Tests for AGUI router execution integration."""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from ag_ui.core import EventType, RunAgentInput

from courtpay_agents.agent.agui.router import run_agent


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
