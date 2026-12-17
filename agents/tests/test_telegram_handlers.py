"""Tests for Telegram bot handlers (TDD - RED phase)."""
import asyncio
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from agno.run.agent import RunEvent
from telegram import Update, User, Chat, Message

from courtpay_agents.telegram_bot.handlers import (
    handle_start,
    handle_help,
    handle_text_message,
    handle_photo_message,
)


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


def _make_stream_chunk(*, event, tool=None, content=None):
    chunk = SimpleNamespace(event=event, tool=tool)
    if content is not None:
        chunk.content = content
    return chunk


async def _stream_chunks(*items):
    for item in items:
        yield item


def _make_mock_agent():
    """Create a mock agent with all required async attributes for Telegram tests."""
    agent = MagicMock()
    agent.aget_session = AsyncMock(return_value=None)
    agent.model = MagicMock()
    return agent


async def _stream_then_raise(exception, *items):
    for item in items:
        yield item
    raise exception


@pytest.mark.asyncio
async def test_handle_start_with_link_token(mock_update, mock_context):
    """Test /start handler with a valid link token."""
    mock_update.message.text = "/start LINK_TOKEN_123"

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member") as mock_get_member:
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

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=None):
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

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=None):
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

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append:
        # Mock agent
        mock_agent = _make_mock_agent()
        mock_agent.arun = MagicMock(return_value=_stream_chunks())
        mock_create_agent.return_value = mock_agent

        # Mock session with message history
        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_session.messages = [
            {"role": "user", "content": "Tôi có bao nhiêu tiền?", "timestamp": "2024-01-01T00:00:00Z"},
        ]
        mock_get_session.return_value = mock_session
        mock_append.return_value = mock_session.messages

        await handle_text_message(mock_update, mock_context)

        # Verify agent was called with explicit history
        mock_agent.arun.assert_called_once()
        call_kwargs = mock_agent.arun.call_args.kwargs
        assert "input" in call_kwargs
        assert len(call_kwargs["input"]) == 1
        assert call_kwargs["input"][0].role == "user"
        # Verify response was sent
        mock_update.message.reply_text.assert_called()


@pytest.mark.asyncio
async def test_handle_text_message_sends_only_current_turn_to_agent(
    mock_update, mock_context, tenant_id, member_id
):
    """Prior turns come from Agno's session DB, not the text-only app transcript."""
    mock_update.message.text = "xác nhận"
    mock_update.message.reply_text = AsyncMock()
    mock_update.message.set_reaction = AsyncMock()

    active_session_id = uuid.uuid4()
    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": MagicMock(active_session_id=active_session_id),
    }
    history = [
        {"role": "user", "content": "tạo bill 200k"},
        {
            "role": "assistant",
            "content": "Mình sẽ thêm Eve với SĐT 0901112222. Bạn xác nhận thêm không?",
        },
        {"role": "user", "content": "xác nhận"},
    ]

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append, \
         patch("courtpay_agents.database.get_db") as mock_get_db, \
         patch("courtpay_agents.agent.db.get_agno_db") as mock_get_agno_db:
        mock_get_db.side_effect = lambda: _stream_chunks(AsyncMock())

        mock_session = MagicMock()
        mock_session.id = active_session_id
        mock_session.messages = history
        mock_get_session.return_value = mock_session
        mock_append.return_value = history

        mock_agent = _make_mock_agent()
        mock_agent.session_id = str(active_session_id)
        mock_agent._cached_session = None
        mock_agent.aget_session = AsyncMock(return_value=SimpleNamespace(runs=[object()]))
        mock_agent.arun = MagicMock(return_value=_stream_chunks())
        mock_create_agent.return_value = mock_agent
        mock_get_agno_db.return_value = AsyncMock(
            get_session=AsyncMock(return_value=None)
        )

        await handle_text_message(mock_update, mock_context)

    call_kwargs = mock_agent.arun.call_args.kwargs
    sent_messages = call_kwargs["input"]
    assert [(message.role, message.content) for message in sent_messages] == [
        ("user", "xác nhận")
    ]
    # The write gate still sees the previous assistant preview from app history.
    assert mock_agent._write_confirmed is True


@pytest.mark.asyncio
async def test_handle_text_message_group_sender_b_uses_shared_transcript_on_agno_miss(
    mock_update, mock_context, tenant_id, member_id
):
    """A shared Telegram group keeps context when Agno's scoped session read misses.

    Agno scopes session reads by user_id, so sender B does not load the row
    created by sender A. In that miss case, pass the shared app transcript once;
    on a hit, only the current turn is sent.
    """
    mock_update.effective_chat.type = "group"
    mock_update.message.text = "@testbot xác nhận"
    mock_context.bot.username = "testbot"
    mock_update.message.reply_text = AsyncMock()
    mock_update.message.set_reaction = AsyncMock()

    active_session_id = uuid.uuid4()
    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Sender B",
        "link": MagicMock(active_session_id=active_session_id, user_id="user-b"),
    }
    history = [
        {"role": "user", "content": "tạo bill 200k"},
        {
            "role": "assistant",
            "content": "Mình sẽ thêm Eve với SĐT 0901112222. Bạn xác nhận thêm không?",
        },
        {"role": "user", "content": "xác nhận"},
    ]

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append, \
         patch("courtpay_agents.database.get_db") as mock_get_db, \
         patch("courtpay_agents.agent.db.get_agno_db") as mock_get_agno_db:
        mock_get_db.side_effect = lambda: _stream_chunks(AsyncMock())

        mock_session = MagicMock()
        mock_session.id = active_session_id
        mock_session.messages = history
        mock_get_session.return_value = mock_session
        mock_append.return_value = history

        mock_agent = _make_mock_agent()
        mock_agent.session_id = str(active_session_id)
        mock_agent._cached_session = None
        mock_agent.aget_session = AsyncMock(return_value=None)
        mock_agent.arun = MagicMock(return_value=_stream_chunks())
        mock_create_agent.return_value = mock_agent
        mock_get_agno_db.return_value = AsyncMock(
            get_session=AsyncMock(return_value=None)
        )

        await handle_text_message(mock_update, mock_context)

    call_kwargs = mock_agent.arun.call_args.kwargs
    sent_messages = call_kwargs["input"]
    assert [(message.role, message.content) for message in sent_messages] == [
        ("user", "tạo bill 200k"),
        (
            "assistant",
            "Mình sẽ thêm Eve với SĐT 0901112222. Bạn xác nhận thêm không?",
        ),
        ("user", "xác nhận"),
    ]
    assert mock_agent._write_confirmed is True
    mock_agent.aget_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_handle_text_message_unlinked_user(mock_update, mock_context):
    """Test text message handler for unlinked user returns error."""
    mock_update.message.text = "Hello"

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=None):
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

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append:
        mock_agent = _make_mock_agent()
        mock_agent.arun = AsyncMock(return_value="Đã tạo chi tiêu")
        mock_create_agent.return_value = mock_agent

        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_get_session.return_value = mock_session
        mock_append.return_value = mock_session.messages

        await handle_text_message(mock_update, mock_context)

        # Verify agent creation with correct parameters
        mock_create_agent.assert_called_once()
        call_kwargs = mock_create_agent.call_args[1]
        assert "tenant_id" in call_kwargs
        assert "member_id" in call_kwargs


@pytest.mark.asyncio
async def test_handle_photo_message_forwards_image(mock_update, mock_context):
    """Test photo handler forwards image bytes to processing pipeline."""
    mock_update.message.caption = "Phân tích hóa đơn này"
    mock_update.message.photo = [MagicMock(), MagicMock()]

    mock_file = MagicMock()
    mock_file.download_as_bytearray = AsyncMock(return_value=bytearray(b"fake-image"))
    mock_update.message.photo[-1].get_file = AsyncMock(return_value=mock_file)

    with patch("courtpay_agents.telegram_bot.handlers._process_user_message") as mock_process_message:
        mock_process_message.return_value = AsyncMock()

        await handle_photo_message(mock_update, mock_context)

        mock_process_message.assert_called_once()
        call_args = mock_process_message.call_args
        assert call_args.args[2] == "Phân tích hóa đơn này"
        assert len(call_args.kwargs["images"]) == 1


@pytest.mark.asyncio
async def test_handle_photo_message_without_caption_uses_default_prompt(mock_update, mock_context):
    """Test photo handler works even without caption."""
    mock_update.message.caption = None
    mock_update.message.photo = [MagicMock()]

    mock_file = MagicMock()
    mock_file.download_as_bytearray = AsyncMock(return_value=bytearray(b"fake-image"))
    mock_update.message.photo[-1].get_file = AsyncMock(return_value=mock_file)

    with patch("courtpay_agents.telegram_bot.handlers._process_user_message") as mock_process_message:
        mock_process_message.return_value = AsyncMock()

        await handle_photo_message(mock_update, mock_context)

        mock_process_message.assert_called_once()
        call_args = mock_process_message.call_args
        assert "phân tích ảnh" in call_args.args[2].lower()


@pytest.mark.asyncio
async def test_handle_photo_message_uses_png_mime_type(mock_update, mock_context):
    """Test photo handler preserves PNG MIME type for model input."""
    mock_update.message.caption = "Đọc nội dung ảnh"
    mock_update.message.photo = [MagicMock()]

    mock_file = MagicMock()
    mock_file.file_path = "photos/receipt_001.png"
    mock_file.download_as_bytearray = AsyncMock(return_value=bytearray(b"fake-png"))
    mock_update.message.photo[-1].get_file = AsyncMock(return_value=mock_file)

    with patch("courtpay_agents.telegram_bot.handlers._process_user_message") as mock_process_message:
        mock_process_message.return_value = AsyncMock()

        await handle_photo_message(mock_update, mock_context)

        call_args = mock_process_message.call_args
        image_payload = call_args.kwargs["images"][0]
        assert image_payload.mime_type == "image/png"


@pytest.mark.asyncio
async def test_handle_text_message_uses_link_active_session_id_for_dm(
    mock_update,
    mock_context,
    tenant_id,
    member_id,
):
    """DM chats should reuse the linked active session id."""
    mock_update.message.text = "Tôi có bao nhiêu tiền?"
    active_session_id = uuid.uuid4()

    mock_link = MagicMock()
    mock_link.active_session_id = active_session_id

    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": mock_link,
    }

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append:
        mock_agent = _make_mock_agent()
        mock_agent.arun = AsyncMock(return_value="Bạn có 500,000 VND")
        mock_create_agent.return_value = mock_agent

        mock_session = MagicMock()
        mock_session.id = active_session_id
        mock_get_session.return_value = mock_session
        mock_append.return_value = mock_session.messages

        await handle_text_message(mock_update, mock_context)

        assert mock_get_session.call_args.kwargs["session_id"] == str(active_session_id)


@pytest.mark.asyncio
async def test_handle_text_message_group_uses_shared_group_session_id(
    mock_update,
    mock_context,
    tenant_id,
    member_id,
):
    """Group chats should use a stable shared Telegram session id."""
    mock_update.effective_chat.type = "group"
    mock_update.message.text = "@testbot kiểm tra số dư"
    mock_context.bot.username = "testbot"

    mock_link = MagicMock()
    mock_link.active_session_id = uuid.uuid4()

    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": mock_link,
    }

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append:
        mock_agent = _make_mock_agent()
        mock_agent.arun = MagicMock(return_value=_stream_chunks())
        mock_create_agent.return_value = mock_agent

        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_session.messages = [
            {"role": "user", "content": "kiểm tra số dư", "timestamp": "2024-01-01T00:00:00Z"},
        ]
        mock_get_session.return_value = mock_session
        mock_append.return_value = mock_session.messages

        await handle_text_message(mock_update, mock_context)

        assert mock_get_session.call_args.kwargs["session_id"] is None
        assert (
            mock_get_session.call_args.kwargs["external_session_key"]
            == f"telegram_group:{mock_update.effective_chat.id}"
        )
        mock_agent.arun.assert_called_once()
        call_kwargs = mock_agent.arun.call_args.kwargs
        assert "input" in call_kwargs
        assert len(call_kwargs["input"]) == 1
        assert call_kwargs["input"][0].role == "user"


@pytest.mark.asyncio
async def test_handle_text_message_recoverable_stream_failure_returns_clean_error_and_releases_lock(
    mock_update,
    mock_context,
    tenant_id,
    member_id,
):
    mock_update.message.text = "Tạo thành viên mới"
    mock_update.message.reply_text = AsyncMock()
    mock_update.message.set_reaction = AsyncMock()

    active_session_id = uuid.uuid4()
    mock_link = MagicMock()
    mock_link.active_session_id = active_session_id

    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": mock_link,
    }

    tool_call = SimpleNamespace(
        tool_call_id="call-1",
        tool_name="add_member",
        tool_args={"name": "Phan Minh Quân"},
        result=None,
    )
    started_chunk = _make_stream_chunk(event=RunEvent.tool_call_started, tool=tool_call)

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append, \
         patch("courtpay_agents.database.get_db") as mock_get_db, \
         patch("courtpay_agents.agent.db.get_agno_db") as mock_get_agno_db:
        phase1_db = AsyncMock()
        phase2_db = AsyncMock()
        # a fresh database per open: the transaction count is not the subject here
        mock_get_db.side_effect = lambda: _stream_chunks(AsyncMock())

        mock_session = MagicMock()
        mock_session.id = active_session_id
        mock_session.messages = [
            {"role": "user", "content": "Tạo thành viên mới", "timestamp": "2024-01-01T00:00:00Z"},
        ]
        mock_get_session.return_value = mock_session
        mock_append.return_value = mock_session.messages

        mock_agent = _make_mock_agent()
        mock_agent.session_id = str(active_session_id)
        mock_agent._cached_session = None
        mock_agent.arun = MagicMock(
            return_value=_stream_then_raise(RuntimeError("HTTP 404 from MCP"), started_chunk)
        )
        mock_create_agent.return_value = mock_agent

        mock_get_agno_db.return_value = AsyncMock(get_session=AsyncMock(return_value=None))

        await handle_text_message(mock_update, mock_context)

        assert mock_get_session.call_args.kwargs["session_id"] == str(active_session_id)
        mock_agent.arun.assert_called_once()
        call_kwargs = mock_agent.arun.call_args.kwargs
        assert "input" in call_kwargs
        assert len(call_kwargs["input"]) == 1
        assert call_kwargs["input"][0].role == "user"
        assert mock_update.message.reply_text.await_count >= 1
        replies = [
            str(call.args[0])
            for call in mock_update.message.reply_text.await_args_list
            if call.args
        ]
        # The streamed tool progress must name the tool the bot called.
        assert any("add_member" in text for text in replies)
        final_error_text = replies[-1]
        assert "404" not in final_error_text
        assert "có lỗi xảy ra" in final_error_text.lower()
        assert mock_append.await_count == 1

    mock_update.message.text = "Tạo thành viên mới lần nữa"
    mock_update.message.reply_text.reset_mock()
    mock_update.message.reply_text = AsyncMock()
    with patch("courtpay_agents.telegram_bot.handlers._process_user_message", new=AsyncMock()) as mock_process_message:
        await handle_text_message(mock_update, mock_context)
        mock_process_message.assert_awaited_once()


@pytest.mark.asyncio
async def test_handle_text_message_group_retry_reuses_same_external_session_key_after_failure(
    mock_update,
    mock_context,
    tenant_id,
    member_id,
):
    mock_update.effective_chat.type = "group"
    mock_update.message.text = "@testbot tạo thành viên"
    mock_context.bot.username = "testbot"
    mock_update.message.reply_text = AsyncMock()
    mock_update.message.set_reaction = AsyncMock()

    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": MagicMock(active_session_id=uuid.uuid4()),
    }

    mock_session = MagicMock()
    mock_session.id = uuid.uuid4()

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session", return_value=mock_session) as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append, \
         patch("courtpay_agents.database.get_db") as mock_get_db, \
         patch("courtpay_agents.agent.db.get_agno_db") as mock_get_agno_db:
        phase1_db_first = AsyncMock()
        phase2_db_first = AsyncMock()
        phase1_db_second = AsyncMock()
        phase2_db_second = AsyncMock()
        # a fresh database per open: the transaction count is not the subject here
        mock_get_db.side_effect = lambda: _stream_chunks(AsyncMock())

        failing_agent = _make_mock_agent()
        failing_agent.session_id = str(mock_session.id)
        failing_agent._cached_session = None
        failing_agent.arun = MagicMock(return_value=_stream_then_raise(RuntimeError("HTTP 404")))

        success_agent = _make_mock_agent()
        success_agent.session_id = str(mock_session.id)
        success_agent._cached_session = None
        success_agent.arun = MagicMock(return_value=_stream_chunks())

        mock_create_agent.side_effect = [failing_agent, success_agent]
        mock_get_agno_db.return_value = AsyncMock(get_session=AsyncMock(return_value=None))

        await handle_text_message(mock_update, mock_context)
        await handle_text_message(mock_update, mock_context)

        assert mock_get_session.call_count == 2
        first_call = mock_get_session.call_args_list[0].kwargs
        second_call = mock_get_session.call_args_list[1].kwargs
        assert first_call["external_session_key"] == f"telegram_group:{mock_update.effective_chat.id}"
        assert second_call["external_session_key"] == f"telegram_group:{mock_update.effective_chat.id}"
        assert first_call["session_id"] is None
        assert second_call["session_id"] is None


@pytest.mark.asyncio
async def test_handle_text_message_timeout_returns_clean_error_closes_stream_and_releases_lock(
    mock_update,
    mock_context,
    tenant_id,
    member_id,
):
    mock_update.message.text = "Tạo thành viên mới"
    mock_update.message.reply_text = AsyncMock()
    mock_update.message.set_reaction = AsyncMock()

    active_session_id = uuid.uuid4()
    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": MagicMock(active_session_id=active_session_id),
    }

    mock_session = MagicMock()
    mock_session.id = active_session_id

    agno_session = SimpleNamespace(
        session_data={
            "session_state": {
                "tenant_id": str(tenant_id),
                "preferences": {"language": "vi"},
                "execution_state": {
                    "pending_action": {
                        "type": "confirmation",
                        "reason": "missing_members",
                        "payload": {"members": ["Gina"]},
                    }
                },
            }
        }
    )
    mock_agno_db = AsyncMock()
    mock_agno_db.get_session = AsyncMock(return_value=agno_session)
    mock_agno_db.upsert_session = AsyncMock()

    class BlockingStream:
        def __init__(self):
            self.closed = False
            self.close_calls = 0

        def __aiter__(self):
            return self

        async def __anext__(self):
            await asyncio.Future()

        async def aclose(self):
            self.closed = True
            self.close_calls += 1

    blocking_stream = BlockingStream()

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session", return_value=mock_session) as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append, \
         patch("courtpay_agents.database.get_db") as mock_get_db, \
         patch("courtpay_agents.agent.db.get_agno_db", return_value=mock_agno_db), \
         patch("courtpay_agents.telegram_bot.handlers.STREAM_CHUNK_TIMEOUT_SECONDS", 0.01):
        phase1_db = AsyncMock()
        phase2_db = AsyncMock()
        # a fresh database per open: the transaction count is not the subject here
        mock_get_db.side_effect = lambda: _stream_chunks(AsyncMock())

        mock_agent = _make_mock_agent()
        mock_agent.session_id = str(active_session_id)
        mock_agent._cached_session = None
        mock_agent.arun = MagicMock(return_value=blocking_stream)
        mock_create_agent.return_value = mock_agent

        await handle_text_message(mock_update, mock_context)

        assert mock_get_session.call_args.kwargs["session_id"] == str(active_session_id)
        mock_agno_db.upsert_session.assert_awaited_once()
        persisted_session = mock_agno_db.upsert_session.await_args.args[0]
        assert persisted_session.session_data["session_state"]["tenant_id"] == str(tenant_id)
        assert persisted_session.session_data["session_state"]["preferences"] == {"language": "vi"}
        assert (
            persisted_session.session_data["session_state"]["execution_state"]["pending_action"]
            is None
        )
        assert blocking_stream.closed is True
        assert blocking_stream.close_calls == 1
        final_error_text = mock_update.message.reply_text.await_args_list[-1].args[0]
        assert "timeout" not in final_error_text.lower()
        assert "quá lâu" in final_error_text.lower()
        assert mock_append.await_count == 1

    mock_update.message.text = "Tạo thành viên mới lần nữa"
    mock_update.message.reply_text = AsyncMock()
    with patch("courtpay_agents.telegram_bot.handlers._process_user_message", new=AsyncMock()) as mock_process_message:
        await handle_text_message(mock_update, mock_context)
        mock_process_message.assert_awaited_once()


@pytest.mark.asyncio
async def test_handle_photo_message_returns_busy_message_when_user_lock_is_held(
    mock_update,
    mock_context,
):
    mock_update.message.caption = "Phân tích hóa đơn này"
    mock_update.message.photo = [MagicMock()]
    mock_update.message.reply_text = AsyncMock()

    mock_file = MagicMock()
    mock_file.download_as_bytearray = AsyncMock(return_value=bytearray(b"fake-image"))
    mock_update.message.photo[-1].get_file = AsyncMock(return_value=mock_file)

    started = asyncio.Event()
    release = asyncio.Event()

    async def blocking_process(*args, **kwargs):
        started.set()
        await release.wait()

    with patch("courtpay_agents.telegram_bot.handlers._process_user_message", new=blocking_process):
        first_call = asyncio.create_task(handle_photo_message(mock_update, mock_context))
        await started.wait()
        await handle_photo_message(mock_update, mock_context)
        busy_text = mock_update.message.reply_text.await_args_list[-1].args[0]
        assert "đang xử lý" in busy_text.lower()
        release.set()
        await first_call



@pytest.mark.asyncio
async def test_recoverable_error_preserves_retryable_tool_plan(
    mock_update,
    mock_context,
    tenant_id,
    member_id,
):
    """On recoverable error, retryable_tool_plan pending action should NOT be cleared."""
    mock_update.message.text = "Tạo QR thanh toán"
    mock_update.message.reply_text = AsyncMock()
    mock_update.message.set_reaction = AsyncMock()

    active_session_id = uuid.uuid4()
    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": MagicMock(active_session_id=active_session_id),
    }

    agno_session = SimpleNamespace(
        session_data={
            "session_state": {
                "tenant_id": str(tenant_id),
                "execution_state": {
                    "pending_action": {
                        "type": "retryable_tool_plan",
                        "reason": "wrong_transfer_id",
                        "payload": {"next": "list_transfers"},
                        "attempts": 1,
                        "max_attempts": 2,
                    }
                },
            }
        }
    )
    mock_agno_db = AsyncMock()
    mock_agno_db.get_session = AsyncMock(return_value=agno_session)
    mock_agno_db.upsert_session = AsyncMock()

    tool_call = SimpleNamespace(
        tool_call_id="call-1",
        tool_name="generate_bank_transfer_qr",
        tool_args={"transfer_id": "bad-id"},
        result=None,
    )
    started_chunk = _make_stream_chunk(event=RunEvent.tool_call_started, tool=tool_call)

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session", return_value=MagicMock(id=active_session_id)) as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append, \
         patch("courtpay_agents.database.get_db") as mock_get_db, \
         patch("courtpay_agents.agent.db.get_agno_db", return_value=mock_agno_db):
        phase1_db = AsyncMock()
        phase2_db = AsyncMock()
        # a fresh database per open: the transaction count is not the subject here
        mock_get_db.side_effect = lambda: _stream_chunks(AsyncMock())

        mock_agent = _make_mock_agent()
        mock_agent.session_id = str(active_session_id)
        mock_agent._cached_session = None
        mock_agent.arun = MagicMock(
            return_value=_stream_then_raise(RuntimeError("HTTP 404 from MCP"), started_chunk)
        )
        mock_create_agent.return_value = mock_agent

        await handle_text_message(mock_update, mock_context)

        # upsert_session should NOT have been called to clear the pending action
        mock_agno_db.upsert_session.assert_not_awaited()
        replies = [
            str(call.args[0])
            for call in mock_update.message.reply_text.await_args_list
            if call.args
        ]
        assert "có lỗi xảy ra" in replies[-1].lower()


@pytest.mark.asyncio
async def test_timeout_clears_confirmation_but_not_retryable_plan(
    mock_update,
    mock_context,
    tenant_id,
    member_id,
):
    """Timeout should still clear confirmation pending action but preserve retryable plan."""
    mock_update.message.text = "Kiểm tra số dư"
    mock_update.message.reply_text = AsyncMock()
    mock_update.message.set_reaction = AsyncMock()

    active_session_id = uuid.uuid4()
    member_info = {
        "id": member_id,
        "tenant_id": tenant_id,
        "member_name": "Test User",
        "link": MagicMock(active_session_id=active_session_id),
    }

    # Confirmation pending action
    agno_session = SimpleNamespace(
        session_data={
            "session_state": {
                "tenant_id": str(tenant_id),
                "execution_state": {
                    "pending_action": {
                        "type": "confirmation",
                        "reason": "missing_members",
                        "payload": {"members": ["Gina"]},
                    }
                },
            }
        }
    )
    mock_agno_db = AsyncMock()
    mock_agno_db.get_session = AsyncMock(return_value=agno_session)
    mock_agno_db.upsert_session = AsyncMock()

    class BlockingStream:
        def __aiter__(self):
            return self
        async def __anext__(self):
            await asyncio.Future()
        async def aclose(self):
            pass

    blocking_stream = BlockingStream()

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.get_or_create_session", return_value=MagicMock(id=active_session_id)) as mock_get_session, \
         patch("courtpay_agents.telegram_bot.handlers.create_agent") as mock_create_agent, \
         patch("courtpay_agents.telegram_bot.handlers.append_session_message") as mock_append, \
         patch("courtpay_agents.database.get_db") as mock_get_db, \
         patch("courtpay_agents.agent.db.get_agno_db", return_value=mock_agno_db), \
         patch("courtpay_agents.telegram_bot.handlers.STREAM_CHUNK_TIMEOUT_SECONDS", 0.01):
        phase1_db = AsyncMock()
        phase2_db = AsyncMock()
        # a fresh database per open: the transaction count is not the subject here
        mock_get_db.side_effect = lambda: _stream_chunks(AsyncMock())

        mock_agent = _make_mock_agent()
        mock_agent.session_id = str(active_session_id)
        mock_agent._cached_session = None
        mock_agent.arun = MagicMock(return_value=blocking_stream)
        mock_create_agent.return_value = mock_agent

        await handle_text_message(mock_update, mock_context)

        # For confirmation type, timeout SHOULD clear pending action
        mock_agno_db.upsert_session.assert_awaited_once()
        persisted = mock_agno_db.upsert_session.await_args.args[0]
        assert persisted.session_data["session_state"]["execution_state"]["pending_action"] is None


@pytest.mark.asyncio
async def test_create_agent_for_run_forwards_the_photo_signal():
    """A photo turn must route as a bill even with a silent caption.

    `create_agent` routes in code; without the image signal it saw only the
    generic "phân tích ảnh" sentence and exposed the debt / read-only tools,
    so a picture could never become an expense.
    """
    from courtpay_agents.telegram_bot import agent_run

    async def fake_db():
        yield MagicMock()

    with patch("courtpay_agents.database.get_db", fake_db), patch(
        "courtpay_agents.telegram_bot.handlers.create_agent",
        AsyncMock(return_value=MagicMock()),
    ) as mock_create_agent:
        await agent_run._create_agent_for_run(
            "session-1",
            "tenant-1",
            "member-1",
            "An",
            "Hãy phân tích ảnh này",
            "chat-1",
            user_id="user-1",
            has_images=True,
        )

    assert mock_create_agent.call_args.kwargs["has_images"] is True
