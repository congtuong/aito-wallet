"""End-to-end test for /start <token> handler with real DB.

Verifies:
  1. A valid, fresh link token is consumed atomically when handle_start runs.
  2. A second /start with the same token yields the invalid-link error reply.
  3. The TelegramLink row is created exactly once with the user/tenant from
     the consumed token.

This is the smoke-equivalent for the 1837-plan integration phase.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select
from telegram import Update, User, Chat, Message

from courtpay_agents.models.tenant_member import TenantMember
from courtpay_agents.models.telegram_link import TelegramLink
from courtpay_agents.models.telegram_link_token import TelegramLinkToken
from courtpay_agents.telegram_bot.handlers import handle_start


def _make_update(user_id: int) -> MagicMock:
    update = MagicMock(spec=Update)
    update.effective_user = MagicMock(spec=User)
    update.effective_user.id = user_id
    update.effective_user.username = "smoke_user"
    update.effective_user.first_name = "Smoke"

    update.effective_chat = MagicMock(spec=Chat)
    update.effective_chat.id = user_id
    update.effective_chat.type = "private"

    update.message = MagicMock(spec=Message)
    update.message.message_id = 1
    update.message.date = datetime.now(timezone.utc)
    update.message.text = f"/start LINK_{user_id}"
    update.message.reply_text = AsyncMock()
    return update


def _make_group_update(user_id: int, chat_id: int) -> MagicMock:
    """A /start issued inside a group chat."""
    update = _make_update(user_id)
    update.effective_chat.id = chat_id
    update.effective_chat.type = "supergroup"
    return update


def _make_context(token: str | None) -> MagicMock:
    ctx = MagicMock()
    ctx.args = [token] if token else []
    ctx.bot.send_chat_action = AsyncMock()
    return ctx


@pytest.mark.asyncio
async def test_handle_start_consumes_token_and_links_telegram_account(
    db_session, user_id, tenant_id
):
    """Fresh token → consumed exactly once, TelegramLink row created."""
    # Seed TenantMember (link_telegram_account joins on user_id).
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=user_id,
        name="Smoke",
        role="member",
        balance=0,
    )
    db_session.add(member)

    # Seed link token (used_at IS NULL, expires_at in future).
    token_value = "E2E_TOKEN_LINK"
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
    link_token = TelegramLinkToken(
        token=token_value,
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=expires_at,
    )
    db_session.add(link_token)
    await db_session.flush()

    update = _make_update(user_id=7777)
    ctx = _make_context(token_value)

    with patch("courtpay_agents.database.get_db") as mock_get_db:
        async def fake_gen():
            yield db_session

        mock_get_db.return_value = fake_gen()

        await handle_start(update, ctx)

    # Token must be stamped used_at after handler runs.
    row = (
        await db_session.execute(
            select(TelegramLinkToken).where(TelegramLinkToken.token == token_value)
        )
    ).scalar_one()
    assert row.used_at is not None, "token must be consumed (used_at stamped)"

    # TelegramLink row must exist with our user_id and chat_id.
    link = (
        await db_session.execute(
            select(TelegramLink).where(TelegramLink.user_id == user_id)
        )
    ).scalar_one()
    assert str(link.telegram_user_id) == "7777"
    assert str(link.telegram_chat_id) == "7777"
    assert link.active_tenant_id == tenant_id

    # Bot must reply with the success message.
    update.message.reply_text.assert_called()
    reply = str(update.message.reply_text.call_args)
    assert "liên kết" in reply.lower() or "linked" in reply.lower()


@pytest.mark.asyncio
async def test_handle_start_replay_yields_invalid_token_reply(
    db_session, user_id, tenant_id
):
    """Second /start with same token must NOT re-link, must reply invalid."""
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=user_id,
        name="Smoke",
        role="member",
        balance=0,
    )
    db_session.add(member)

    token_value = "E2E_TOKEN_REPLAY"
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
    link_token = TelegramLinkToken(
        token=token_value,
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=expires_at,
    )
    db_session.add(link_token)
    await db_session.flush()

    update = _make_update(user_id=8888)
    ctx = _make_context(token_value)

    def _fresh_gen():
        async def gen():
            yield db_session

        return gen()

    with patch("courtpay_agents.database.get_db") as mock_get_db:
        # First call: succeeds
        mock_get_db.return_value = _fresh_gen()
        await handle_start(update, ctx)
        first_reply = str(update.message.reply_text.call_args)
        update.message.reply_text.reset_mock()

        # Second call: replay (fresh generator so anext doesn't blow up)
        mock_get_db.return_value = _fresh_gen()
        await handle_start(update, ctx)
        second_reply = str(update.message.reply_text.call_args)

    # First was success, second was invalid/expired.
    assert "liên kết" in first_reply.lower()
    assert any(
        marker in second_reply.lower()
        for marker in ("hết hạn", "invalid", "không hợp lệ")
    ), f"expected invalid reply, got: {second_reply}"

    # TelegramLink still exists with our user, but only one row.
    links = (
        await db_session.execute(
            select(TelegramLink).where(TelegramLink.user_id == user_id)
        )
    ).scalars().all()
    assert len(links) == 1, "replay must NOT create a second TelegramLink row"


@pytest.mark.asyncio
async def test_start_in_group_chat_does_not_link(db_session, user_id, tenant_id):
    """A /start issued in a group must not store the group as the DM chat.

    The stored chat id is where every notification goes: a link made in a
    group would show one member's debt to everybody in it.
    """
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=user_id,
        name="Smoke",
        role="member",
        balance=0,
    )
    db_session.add(member)

    token_value = "E2E_TOKEN_GROUP"
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
    db_session.add(
        TelegramLinkToken(
            token=token_value,
            user_id=user_id,
            tenant_id=tenant_id,
            expires_at=expires_at,
        )
    )
    await db_session.flush()

    update = _make_group_update(user_id=8888, chat_id=-1001234567890)
    ctx = _make_context(token_value)

    with patch("courtpay_agents.database.get_db") as mock_get_db:

        async def fake_gen():
            yield db_session

        mock_get_db.return_value = fake_gen()

        await handle_start(update, ctx)

    links = list(
        (
            await db_session.execute(
                select(TelegramLink).where(TelegramLink.user_id == user_id)
            )
        )
        .scalars()
        .all()
    )
    assert links == []
    reply = str(update.message.reply_text.call_args).lower()
    assert "chat riêng" in reply


@pytest.mark.asyncio
async def test_private_start_repairs_a_group_chat_link(db_session, user_id, tenant_id):
    """Relinking privately is the recovery path for a group-chat destination."""
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=user_id,
        name="Smoke",
        role="member",
        balance=0,
    )
    db_session.add(member)
    db_session.add(
        TelegramLink(
            id=uuid.uuid4(),
            user_id=user_id,
            telegram_chat_id="-1001234567890",
            telegram_user_id="7777",
        )
    )
    token_value = "E2E_TOKEN_REPAIR"
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
    db_session.add(
        TelegramLinkToken(
            token=token_value,
            user_id=user_id,
            tenant_id=tenant_id,
            expires_at=expires_at,
        )
    )
    await db_session.flush()

    update = _make_update(user_id=7777)  # private chat
    ctx = _make_context(token_value)

    with patch("courtpay_agents.database.get_db") as mock_get_db:

        async def fake_gen():
            yield db_session

        mock_get_db.return_value = fake_gen()

        await handle_start(update, ctx)

    link = (
        await db_session.execute(
            select(TelegramLink).where(TelegramLink.user_id == user_id)
        )
    ).scalar_one()
    assert str(link.telegram_chat_id) == "7777"
    reply = str(update.message.reply_text.call_args).lower()
    assert "thành công" in reply


@pytest.mark.asyncio
async def test_start_refuses_an_account_linked_to_another_member(
    db_session, user_id, tenant_id
):
    """A Telegram user already linked elsewhere must not be stolen."""
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=user_id,
        name="Smoke",
        role="member",
        balance=0,
    )
    db_session.add(member)
    other_user = uuid.uuid4()
    db_session.add(
        TelegramLink(
            id=uuid.uuid4(),
            user_id=other_user,
            telegram_chat_id="555",
            telegram_user_id="7777",
        )
    )
    token_value = "E2E_TOKEN_OTHER"
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
    db_session.add(
        TelegramLinkToken(
            token=token_value,
            user_id=user_id,
            tenant_id=tenant_id,
            expires_at=expires_at,
        )
    )
    await db_session.flush()

    update = _make_update(user_id=7777)
    ctx = _make_context(token_value)

    with patch("courtpay_agents.database.get_db") as mock_get_db:

        async def fake_gen():
            yield db_session

        mock_get_db.return_value = fake_gen()

        await handle_start(update, ctx)

    link = (
        await db_session.execute(
            select(TelegramLink).where(TelegramLink.telegram_user_id == "7777")
        )
    ).scalar_one()
    assert link.user_id == other_user
    assert str(link.telegram_chat_id) == "555"
    reply = str(update.message.reply_text.call_args).lower()
    assert "tài khoản khác" in reply
