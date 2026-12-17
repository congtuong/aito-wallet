"""A failed agent run must not be reported to the user as a success."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from agno.media import Image
from agno.run.agent import RunErrorEvent, RunEvent

from courtpay_agents.agent.execution.interceptor import _write_confirmation_block
from courtpay_agents.telegram_bot import agent_run


def _update() -> MagicMock:
    update = MagicMock()
    update.message.reply_text = AsyncMock()
    return update


def _reply_texts(update: MagicMock) -> list[str]:
    return [call.args[0] for call in update.message.reply_text.await_args_list]


def test_current_turn_message_carries_the_attached_image():
    image = Image(content=b"png", mime_type="image/png")

    messages = agent_run._build_agno_messages("doc hoa don", [image])

    assert len(messages) == 1
    assert messages[0].role == "user"
    assert messages[0].content == "doc hoa don"
    assert messages[0].images == [image]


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
async def test_tool_calls_are_streamed_to_the_chat():
    update = _update()
    progress = MagicMock()
    progress.edit_text = AsyncMock()
    update.message.reply_text = AsyncMock(return_value=progress)
    state = agent_run._TelegramRunState()

    started = SimpleNamespace(
        event=RunEvent.tool_call_started,
        tool=SimpleNamespace(
            tool_call_id="call-1",
            tool_name="create_expense",
            tool_args={"total_amount": 200000},
        ),
    )
    completed = SimpleNamespace(
        event=RunEvent.tool_call_completed,
        tool=SimpleNamespace(
            tool_call_id="call-1",
            tool_name="create_expense",
            result='{"success": true}',
        ),
    )

    async def stream(agent, messages, kwargs):
        yield started
        yield completed

    with patch.object(agent_run, "_iterate_agent_stream", stream):
        await agent_run._consume_agent_stream(None, [], {}, update, state)

    assert state.status_msg is progress
    posted = update.message.reply_text.await_args.args[0]
    assert "Đang gọi" in posted
    assert "create_expense" in posted
    edited = progress.edit_text.await_args.args[0]
    assert "Thành công" in edited
    assert "create_expense" in edited


@pytest.mark.asyncio
async def test_failed_tool_envelope_is_not_shown_as_success():
    """MCP failure envelopes (dict, JSON, Python repr) must display as failed."""
    gate_result = str(
        _write_confirmation_block(
            "settle_all_debts", SimpleNamespace(_write_confirmed=False)
        )
    )
    for result in (
        {"success": False, "message": "blocked"},
        '{"success": false, "message": "blocked"}',
        gate_result,
    ):
        update = _update()
        progress = MagicMock()
        progress.edit_text = AsyncMock()
        update.message.reply_text = AsyncMock(return_value=progress)
        state = agent_run._TelegramRunState()
        started = SimpleNamespace(
            event=RunEvent.tool_call_started,
            tool=SimpleNamespace(
                tool_call_id="call-1",
                tool_name="settle_all_debts",
                tool_args={},
            ),
        )
        completed = SimpleNamespace(
            event=RunEvent.tool_call_completed,
            tool=SimpleNamespace(
                tool_call_id="call-1",
                tool_name="settle_all_debts",
                result=result,
            ),
        )

        async def stream(agent, messages, kwargs, completed=completed):
            yield started
            yield completed

        with patch.object(agent_run, "_iterate_agent_stream", stream):
            await agent_run._consume_agent_stream(None, [], {}, update, state)

        edited = progress.edit_text.await_args.args[0]
        assert "Thất bại" in edited, result
        assert "Thành công" not in edited, result


@pytest.mark.asyncio
async def test_final_response_keeps_the_streamed_tool_log():
    update = _update()
    state = agent_run._TelegramRunState()
    progress = MagicMock()
    progress.delete = AsyncMock()
    state.status_msg = progress
    state.full_response = "Xong."

    await agent_run._send_final_response(update, state)

    progress.delete.assert_not_awaited()
    assert _reply_texts(update) == ["Xong."]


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
