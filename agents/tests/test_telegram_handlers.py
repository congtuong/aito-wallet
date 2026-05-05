"""Tests for Telegram bot handlers (TDD - RED phase)."""
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from telegram import Update, User, Chat, Message
from telegram.ext import Application

from app.telegram_bot.handlers import handle_start, handle_help, handle_text_message
from app.telegram_bot.auth import get_linked_member


@pytest.fixture
def mock_update():
    """Mock Telegram Update object."""
    update = MagicMock(spec=Update)
    update.effective_user = MagicMock(spec=User)
    update.effective_user.id = 123456
    update.effective_user.username = "testuser"
    update.effective_user.first_name = "Test"

    update.effective_chat = MagicMock(spec=Chat)
    update.effective_chat.id = 123456

    update.message = MagicMock(spec=Message)
    update.message.message_id = 1
    update.message.date = datetime.now(timezone.utc)

    return update


@pytest.fixture
def mock_context():
    """Mock Telegram Context object."""
    context = MagicMock()
    context.args = []
    context.bot.send_chat_action = AsyncMock()
    return context


@pytest.mark.asyncio
async def test_handle_start_with_link_token(mock_update, mock_context):
    """Test /start handler with a valid link token."""
    mock_update.message.text = "/start LINK_TOKEN_123"

    with patch("app.telegram_bot.handlers.get_linked_member") as mock_get_member:
        mock_member = MagicMock()
        mock_member.id = uuid.uuid4()
        mock_member.member_name = "Test User"
        mock_get_member.return_value = mock_member

        await handle_start(mock_update, mock_context)

        # Verify bot sent welcome message
        mock_update.message.reply_text.assert_called()
        call_args = mock_update.message.reply_text.call_args
        assert "chào" in str(call_args).lower() or "xin chào" in str(call_args).lower()


@pytest.mark.asyncio
async def test_handle_start_without_link(mock_update, mock_context):
    """Test /start handler when user is not linked."""
    mock_update.message.text = "/start"

    with patch("app.telegram_bot.handlers.get_linked_member", return_value=None):
        await handle_start(mock_update, mock_context)

        # Verify bot sent instruction to link account
        mock_update.message.reply_text.assert_called()
        call_args = mock_update.message.reply_text.call_args
        reply_text = str(call_args)
        assert "link" in reply_text.lower() or "liên kết" in reply_text.lower()


@pytest.mark.asyncio
async def test_handle_help(mock_update, mock_context):
    """Test /help handler."""
    mock_update.message.text = "/help"

    with patch("app.telegram_bot.handlers.get_linked_member", return_value=None):
        await handle_help(mock_update, mock_context)

        # Verify help message was sent
        mock_update.message.reply_text.assert_called()


@pytest.mark.asyncio
async def test_handle_text_message_linked_user(mock_update, mock_context, tenant_id, member_id):
    """Test text message handler for linked user forwards to agent."""
    mock_update.message.text = "Tôi có bao nhiêu tiền?"

    # Mock link with no active session (will auto-resolve)
    mock_link = MagicMock()
    mock_link.active_session_id = None

    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": mock_link,
    }

    with patch("app.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("app.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("app.telegram_bot.handlers.get_or_create_session") as mock_get_session, \
         patch("app.telegram_bot.handlers.save_message"):
        # Mock agent
        mock_agent = MagicMock()
        mock_agent.arun = AsyncMock(return_value="Bạn có 500,000 VND")
        mock_create_agent.return_value = mock_agent

        # Mock session
        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_get_session.return_value = mock_session

        await handle_text_message(mock_update, mock_context)

        # Verify agent was called
        mock_agent.arun.assert_called_once_with("Tôi có bao nhiêu tiền?", stream=True)
        # Verify response was sent
        mock_update.message.reply_text.assert_called()


@pytest.mark.asyncio
async def test_handle_text_message_unlinked_user(mock_update, mock_context):
    """Test text message handler for unlinked user returns error."""
    mock_update.message.text = "Hello"

    with patch("app.telegram_bot.handlers.get_linked_member", return_value=None):
        await handle_text_message(mock_update, mock_context)

        # Verify error message sent
        mock_update.message.reply_text.assert_called()
        call_args = mock_update.message.reply_text.call_args
        reply_text = str(call_args)
        assert "chưa liên kết" in reply_text.lower() or "not linked" in reply_text.lower()


@pytest.mark.asyncio
async def test_handle_text_message_forwards_to_agent(mock_update, mock_context, tenant_id, member_id):
    """Test that text messages are correctly forwarded to agent with context."""
    mock_update.message.text = "Tạo chi tiêu mới 500k"
    mock_update.effective_user.id = 123456

    mock_link = MagicMock()
    mock_link.active_session_id = None

    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": mock_link,
    }

    with patch("app.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("app.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("app.telegram_bot.handlers.get_or_create_session") as mock_get_session, \
         patch("app.telegram_bot.handlers.save_message"):
        mock_agent = MagicMock()
        mock_agent.arun = AsyncMock(return_value="Đã tạo chi tiêu")
        mock_create_agent.return_value = mock_agent

        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_get_session.return_value = mock_session

        await handle_text_message(mock_update, mock_context)

        # Verify agent creation with correct parameters
        mock_create_agent.assert_called_once()
        call_kwargs = mock_create_agent.call_args[1]
        assert "tenant_id" in call_kwargs
        assert "member_id" in call_kwargs
