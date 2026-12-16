# ruff: noqa: EXE002
"""AG-UI streaming: text before a tool call stays before that tool call."""

from types import SimpleNamespace

import pytest
from ag_ui.core import EventType
from agno.run.agent import RunEvent

from courtpay_agents.agent.agui.events import (
    async_stream_agno_response_as_agui_events,
)


def _content_chunk(text: str):
    return SimpleNamespace(
        event=RunEvent.run_content,
        content=text,
        messages=None,
    )


def _tool_chunk(event: RunEvent, tool):
    return SimpleNamespace(event=event, tool=tool)


def _completed_chunk():
    return SimpleNamespace(event=RunEvent.run_completed)


@pytest.mark.asyncio
async def test_buffered_text_is_emitted_before_the_following_tool_call():
    tool = SimpleNamespace(
        tool_call_id="call-1",
        tool_name="get_balance",
        tool_args={},
        result={"success": True},
    )

    async def stream():
        yield _content_chunk("Mình sẽ kiểm tra số dư. ")
        yield _tool_chunk(RunEvent.tool_call_started, tool)
        yield _tool_chunk(RunEvent.tool_call_completed, tool)
        yield _completed_chunk()

    events = [
        event
        async for event in async_stream_agno_response_as_agui_events(
            stream(), "thread-1", "run-1", ("get_balance",)
        )
    ]
    types = [event.type for event in events]

    assert types.index(EventType.TEXT_MESSAGE_START) < types.index(
        EventType.TOOL_CALL_START
    )
    assert types.index(EventType.TEXT_MESSAGE_CONTENT) < types.index(
        EventType.TOOL_CALL_START
    )
    assert types.index(EventType.TEXT_MESSAGE_END) < types.index(
        EventType.TOOL_CALL_START
    )
