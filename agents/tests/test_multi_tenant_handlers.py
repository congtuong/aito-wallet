"""Tests for multi-tenant Telegram handlers (TDD - RED phase)."""
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from telegram import Update, User, Chat, Message


async def fake_db():
    yield _mock_db_gen()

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
def mock_callback_update():
    """Mock Telegram Update with callback_query."""
    update = MagicMock(spec=Update)
    update.callback_query = MagicMock()
    update.callback_query.answer = AsyncMock()
    update.callback_query.edit_message_text = AsyncMock()
    update.callback_query.from_user = MagicMock()
    update.callback_query.from_user.id = 123456
    update.callback_query.message = MagicMock(spec=Message)
    update.effective_user = MagicMock(spec=User)
    update.effective_user.id = 123456
    return update


@pytest.fixture
def mock_context():
    """Mock Telegram Context."""
    context = MagicMock()
    context.args = []
    context.bot.send_chat_action = AsyncMock()
    return context


def _make_member_info(tenant_id=None, member_id=None, link=None):
    """Create a member info dict matching get_linked_member return format."""
    return {
        "id": member_id or uuid.uuid4(),
        "tenant_id": tenant_id or uuid.uuid4(),
        "member_name": "Test User",
        "link": link,
    }


def _mock_db_gen():
    """Create a mock async generator that yields a mock db session."""
    db = AsyncMock()
    db.commit = AsyncMock()
    db.flush = AsyncMock()
    return db


# --- /switch ---


@pytest.mark.asyncio
async def test_handle_switch_shows_inline_keyboard(mock_update, mock_context):
    """Shows inline keyboard with tenant buttons when user has 2+ tenants."""
    from courtpay_agents.telegram_bot.handlers import handle_switch

    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()
    link_mock = MagicMock()
    link_mock.active_tenant_id = tenant_a

    member_info = _make_member_info(tenant_id=tenant_a, link=link_mock)
    tenants = [
        {"tenant_id": tenant_a, "tenant_name": "Club A", "member_id": uuid.uuid4(), "member_name": "User", "role": "member"},
        {"tenant_id": tenant_b, "tenant_name": "Club B", "member_id": uuid.uuid4(), "member_name": "User", "role": "admin"},
    ]


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.get_user_tenants", return_value=tenants), \
         patch("courtpay_agents.database.get_db", fake_db):
        await handle_switch(mock_update, mock_context)

        mock_update.message.reply_text.assert_called_once()
        call_kwargs = mock_update.message.reply_text.call_args[1]
        assert "reply_markup" in call_kwargs


@pytest.mark.asyncio
async def test_handle_switch_single_tenant(mock_update, mock_context):
    """Shows message when user only has 1 tenant."""
    from courtpay_agents.telegram_bot.handlers import handle_switch

    tenant_a = uuid.uuid4()
    link_mock = MagicMock()
    link_mock.active_tenant_id = tenant_a

    member_info = _make_member_info(tenant_id=tenant_a, link=link_mock)
    tenants = [
        {"tenant_id": tenant_a, "tenant_name": "Club A", "member_id": uuid.uuid4(), "member_name": "User", "role": "member"},
    ]


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.get_user_tenants", return_value=tenants), \
         patch("courtpay_agents.database.get_db", fake_db):
        await handle_switch(mock_update, mock_context)

        reply_text = mock_update.message.reply_text.call_args[0][0]
        assert "nhóm" in reply_text or "1" in reply_text


@pytest.mark.asyncio
async def test_handle_switch_not_linked(mock_update, mock_context):
    """Shows error when user is not linked."""
    from courtpay_agents.telegram_bot.handlers import handle_switch


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=None), \
         patch("courtpay_agents.database.get_db", fake_db):
        await handle_switch(mock_update, mock_context)

        reply_text = mock_update.message.reply_text.call_args[0][0]
        assert "chưa liên kết" in reply_text or "liên kết" in reply_text


# --- /sessions ---


@pytest.mark.asyncio
async def test_handle_sessions_shows_inline_keyboard(mock_update, mock_context):
    """Shows session list with inline buttons."""
    from courtpay_agents.telegram_bot.handlers import handle_sessions

    link_mock = MagicMock()
    link_mock.active_session_id = None
    member_info = _make_member_info(link=link_mock)

    session_mock = MagicMock()
    session_mock.id = uuid.uuid4()
    session_mock.name = "Thang 5"
    session_mock.updated_at = datetime.now(timezone.utc)
    session_mock.messages = ["msg1", "msg2"]


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.get_sessions_for_member", return_value=[session_mock]), \
         patch("courtpay_agents.database.get_db", fake_db):
        await handle_sessions(mock_update, mock_context)

        mock_update.message.reply_text.assert_called_once()
        call_kwargs = mock_update.message.reply_text.call_args[1]
        assert "reply_markup" in call_kwargs


@pytest.mark.asyncio
async def test_handle_sessions_empty(mock_update, mock_context):
    """Shows message when no sessions exist."""
    from courtpay_agents.telegram_bot.handlers import handle_sessions

    link_mock = MagicMock()
    link_mock.active_session_id = None
    member_info = _make_member_info(link=link_mock)


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.get_sessions_for_member", return_value=[]), \
         patch("courtpay_agents.database.get_db", fake_db):
        await handle_sessions(mock_update, mock_context)

        reply_text = mock_update.message.reply_text.call_args[0][0]
        assert "chua co" in reply_text.lower() or "session" in reply_text.lower()


# --- /new ---


@pytest.mark.asyncio
async def test_handle_new_session_creates_session(mock_update, mock_context):
    """Creates a new session and sets it as active."""
    from courtpay_agents.telegram_bot.handlers import handle_new_session

    link_mock = MagicMock()
    link_mock.active_session_id = None
    tenant_id = uuid.uuid4()
    member_info = _make_member_info(tenant_id=tenant_id, link=link_mock)

    new_session = MagicMock()
    new_session.id = uuid.uuid4()

    mock_context.args = ["Thang", "5"]


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.create_new_session", return_value=new_session) as mock_create, \
         patch("courtpay_agents.telegram_bot.handlers.set_active_session", new_callable=AsyncMock) as mock_set, \
         patch("courtpay_agents.database.get_db", fake_db):
        await handle_new_session(mock_update, mock_context)

        mock_create.assert_called_once()
        assert mock_create.call_args[1]["name"] == "Thang 5"
        mock_set.assert_called_once()


@pytest.mark.asyncio
async def test_handle_new_session_no_name(mock_update, mock_context):
    """Creates session without name when no args provided."""
    from courtpay_agents.telegram_bot.handlers import handle_new_session

    link_mock = MagicMock()
    link_mock.active_session_id = None
    member_info = _make_member_info(link=link_mock)

    new_session = MagicMock()
    new_session.id = uuid.uuid4()
    mock_context.args = []


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.telegram_bot.handlers.create_new_session", return_value=new_session) as mock_create, \
         patch("courtpay_agents.telegram_bot.handlers.set_active_session", new_callable=AsyncMock), \
         patch("courtpay_agents.database.get_db", fake_db):
        await handle_new_session(mock_update, mock_context)

        assert mock_create.call_args[1]["name"] is None


# --- /delete ---


@pytest.mark.asyncio
async def test_handle_delete_session_shows_confirmation(mock_update, mock_context):
    """Shows confirmation inline keyboard before deleting."""
    from courtpay_agents.telegram_bot.handlers import handle_delete_session

    session_id = uuid.uuid4()
    link_mock = MagicMock()
    link_mock.active_session_id = session_id
    member_info = _make_member_info(link=link_mock)


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.database.get_db", fake_db):
        await handle_delete_session(mock_update, mock_context)

        mock_update.message.reply_text.assert_called_once()
        call_kwargs = mock_update.message.reply_text.call_args[1]
        assert "reply_markup" in call_kwargs


@pytest.mark.asyncio
async def test_handle_delete_session_no_active_session(mock_update, mock_context):
    """Shows error when no active session."""
    from courtpay_agents.telegram_bot.handlers import handle_delete_session

    link_mock = MagicMock()
    link_mock.active_session_id = None
    member_info = _make_member_info(link=link_mock)


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member", return_value=member_info), \
         patch("courtpay_agents.database.get_db", fake_db):
        await handle_delete_session(mock_update, mock_context)

        reply_text = mock_update.message.reply_text.call_args[0][0]
        assert "khong co" in reply_text.lower() or "session" in reply_text.lower()


# --- callback handler ---


@pytest.mark.asyncio
async def test_handle_callback_switch_tenant(mock_callback_update, mock_context):
    """Callback handler switches active tenant."""
    from courtpay_agents.telegram_bot.handlers import handle_callback

    new_tenant = uuid.uuid4()
    mock_callback_update.callback_query.data = f"switch_tenant:{new_tenant}"

    link_mock = MagicMock()
    link_mock.active_tenant_id = None


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member") as mock_get, \
         patch("courtpay_agents.telegram_bot.handlers.set_active_tenant", new_callable=AsyncMock) as mock_set, \
         patch("courtpay_agents.telegram_bot.handlers.get_user_tenants", return_value=[
             {"tenant_id": new_tenant, "tenant_name": "Club A", "member_id": uuid.uuid4(), "member_name": "User", "role": "member"},
         ]), \
         patch("courtpay_agents.database.get_db", fake_db):
        mock_get.return_value = _make_member_info(tenant_id=new_tenant, link=link_mock)
        await handle_callback(mock_callback_update, mock_context)

        mock_set.assert_called_once()
        mock_callback_update.callback_query.answer.assert_called_once()


@pytest.mark.asyncio
async def test_handle_callback_switch_tenant_rejects_non_member(
    mock_callback_update, mock_context
):
    """A forged switch_tenant callback cannot activate a tenant the user is not in."""
    from courtpay_agents.telegram_bot.handlers import handle_callback

    foreign_tenant = uuid.uuid4()
    mock_callback_update.callback_query.data = f"switch_tenant:{foreign_tenant}"

    link_mock = MagicMock()
    link_mock.active_tenant_id = None

    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member") as mock_get, \
         patch("courtpay_agents.telegram_bot.handlers.set_active_tenant", new_callable=AsyncMock) as mock_set, \
         patch("courtpay_agents.telegram_bot.handlers.get_user_tenants", return_value=[
             {"tenant_id": uuid.uuid4(), "tenant_name": "Club A", "member_id": uuid.uuid4(), "member_name": "User", "role": "member"},
         ]), \
         patch("courtpay_agents.database.get_db", fake_db):
        mock_get.return_value = _make_member_info(link=link_mock)
        await handle_callback(mock_callback_update, mock_context)

        mock_set.assert_not_called()
        text = mock_callback_update.callback_query.edit_message_text.call_args.args[0]
        assert "không thuộc" in text


@pytest.mark.asyncio
async def test_handle_callback_switch_session(mock_callback_update, mock_context):
    """Callback handler switches active session."""
    from courtpay_agents.telegram_bot.handlers import handle_callback

    session_id = uuid.uuid4()
    mock_callback_update.callback_query.data = f"switch_session:{session_id}"

    link_mock = MagicMock()
    link_mock.active_session_id = None


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member") as mock_get, \
         patch("courtpay_agents.telegram_bot.handlers.set_active_session", new_callable=AsyncMock) as mock_set, \
         patch("courtpay_agents.database.get_db", fake_db):
        mock_get.return_value = _make_member_info(link=link_mock)
        await handle_callback(mock_callback_update, mock_context)

        mock_set.assert_called_once()
        mock_callback_update.callback_query.answer.assert_called_once()


@pytest.mark.asyncio
async def test_handle_callback_new_session(mock_callback_update, mock_context):
    """Callback handler creates a new session."""
    from courtpay_agents.telegram_bot.handlers import handle_callback

    mock_callback_update.callback_query.data = "new_session"

    link_mock = MagicMock()
    link_mock.active_session_id = None

    new_session = MagicMock()
    new_session.id = uuid.uuid4()


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member") as mock_get, \
         patch("courtpay_agents.telegram_bot.handlers.create_new_session", return_value=new_session) as mock_create, \
         patch("courtpay_agents.telegram_bot.handlers.set_active_session", new_callable=AsyncMock) as mock_set, \
         patch("courtpay_agents.database.get_db", fake_db):
        mock_get.return_value = _make_member_info(link=link_mock)
        await handle_callback(mock_callback_update, mock_context)

        mock_create.assert_called_once()
        mock_set.assert_called_once()


@pytest.mark.asyncio
async def test_handle_callback_delete_session(mock_callback_update, mock_context):
    """Callback handler deletes a session."""
    from courtpay_agents.telegram_bot.handlers import handle_callback

    session_id = uuid.uuid4()
    mock_callback_update.callback_query.data = f"delete_session:{session_id}"

    link_mock = MagicMock()
    link_mock.active_session_id = session_id


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member") as mock_get, \
         patch("courtpay_agents.telegram_bot.handlers.delete_session", return_value=True) as mock_del, \
         patch("courtpay_agents.database.get_db", fake_db):
        mock_get.return_value = _make_member_info(link=link_mock)
        await handle_callback(mock_callback_update, mock_context)

        mock_del.assert_called_once()
        assert link_mock.active_session_id is None


@pytest.mark.asyncio
async def test_handle_callback_delete_session_keeps_other_active_session(
    mock_callback_update,
    mock_context,
):
    """Deleting a non-active session does not clear the current active session."""
    from courtpay_agents.telegram_bot.handlers import handle_callback

    active_session_id = uuid.uuid4()
    deleted_session_id = uuid.uuid4()
    mock_callback_update.callback_query.data = f"delete_session:{deleted_session_id}"

    link_mock = MagicMock()
    link_mock.active_session_id = active_session_id


    with patch("courtpay_agents.telegram_bot.handlers.get_linked_member") as mock_get, \
         patch("courtpay_agents.telegram_bot.handlers.delete_session", return_value=True) as mock_del, \
         patch("courtpay_agents.database.get_db", fake_db):
        mock_get.return_value = _make_member_info(link=link_mock)
        await handle_callback(mock_callback_update, mock_context)

        mock_del.assert_called_once()
        assert link_mock.active_session_id == active_session_id


@pytest.mark.asyncio
async def test_handle_callback_cancel(mock_callback_update, mock_context):
    """Callback handler cancels with message."""
    from courtpay_agents.telegram_bot.handlers import handle_callback

    mock_callback_update.callback_query.data = "cancel"

    await handle_callback(mock_callback_update, mock_context)

    mock_callback_update.callback_query.edit_message_text.assert_called_once()
