"""Tests for the manual-command reply helpers."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from courtpay_agents.telegram_bot import _manual_common


def _make_update(chat_type: str):
    update = MagicMock()
    update.effective_chat = MagicMock(type=chat_type)
    update.effective_user = MagicMock(id=424242)
    update.message = AsyncMock()
    return update


def _make_context():
    context = MagicMock()
    context.bot.send_message = AsyncMock()
    return context


@pytest.mark.asyncio
async def test_reply_text_private_answers_the_message_once():
    """A DM command replies in the chat exactly once (no self-recursion)."""
    update = _make_update("private")
    context = _make_context()

    await _manual_common._reply_text(update, context, "hello")

    update.message.reply_text.assert_awaited_once_with("hello")
    context.bot.send_message.assert_not_awaited()


@pytest.mark.asyncio
async def test_reply_text_group_dms_caller_then_acks_group_once():
    """A group command DMs the details and posts one short group ack."""
    update = _make_update("supergroup")
    context = _make_context()

    await _manual_common._reply_text(update, context, "debt details")

    context.bot.send_message.assert_awaited_once()
    assert context.bot.send_message.await_args.kwargs["chat_id"] == 424242
    assert context.bot.send_message.await_args.kwargs["text"] == "debt details"

    update.message.reply_text.assert_awaited_once()
    assert "tin nhắn riêng" in update.message.reply_text.await_args.args[0]
