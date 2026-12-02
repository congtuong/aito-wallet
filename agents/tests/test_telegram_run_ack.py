"""A failed agent run must not be reported to the user as a success."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from agno.run.agent import RunErrorEvent

from courtpay_agents.telegram_bot import agent_run


def _update() -> MagicMock:
    update = MagicMock()
    update.message.reply_text = AsyncMock()
    return update


def _reply_texts(update: MagicMock) -> list[str]:
    return [call.args[0] for call in update.message.reply_text.await_args_list]


@pytest.mark.asyncio
async def test_provider_error_is_reported_instead_of_a_success_ack():
    """The dead-key case: agno yields run_error, no tools, no content."""
    update = _update()
    state = agent_run._TelegramRunState()

    async def failing_stream(agent, messages, kwargs):
        yield RunErrorEvent(content="Incorrect API key provided")

    with patch.object(agent_run, "_iterate_agent_stream", failing_stream):
        await agent_run._consume_agent_stream(None, [], {}, update, state)

    assert state.error_message == "Incorrect API key provided"
    assert state.full_response == ""
    assert state.tracker.order == []

    await agent_run._send_final_response(update, state)

    texts = _reply_texts(update)
    assert len(texts) == 1
    assert "Không xử lý được" in texts[0]
    assert "Đã xử lý" not in texts[0]


@pytest.mark.asyncio
async def test_empty_turn_without_tools_or_error_is_not_reported_as_success():
    update = _update()
    state = agent_run._TelegramRunState()

    await agent_run._send_final_response(update, state)

    texts = _reply_texts(update)
    assert len(texts) == 1
    assert "Không xử lý được" in texts[0]


@pytest.mark.asyncio
async def test_tool_only_turn_still_acknowledges_completion():
    update = _update()
    state = agent_run._TelegramRunState()
    state.tracker.add_call("call-1", "create_expense", {})

    await agent_run._send_final_response(update, state)

    texts = _reply_texts(update)
    assert texts == ["✅ Đã xử lý xong."]


@pytest.mark.asyncio
async def test_error_after_tool_text_is_still_flagged():
    """Partial prose is shown, but the failure is not swallowed as success."""
    update = _update()
    state = agent_run._TelegramRunState()

    async def failing_stream(agent, messages, kwargs):
        yield RunErrorEvent(content="upstream timeout")

    with patch.object(agent_run, "_iterate_agent_stream", failing_stream):
        await agent_run._consume_agent_stream(None, [], {}, update, state)

    state.tracker.add_call("call-1", "create_expense", {})
    await agent_run._send_final_response(update, state)

    texts = _reply_texts(update)
    assert "Không xử lý được" in texts[0]
