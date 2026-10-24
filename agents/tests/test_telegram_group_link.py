"""Tests for /link_group command handler (multi-group + squat prevention)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from telegram.constants import ChatMemberStatus

from courtpay_agents.models.tenant_telegram_group import (
    TenantGroupLinkToken,
    TenantTelegramGroup,
)
from courtpay_agents.telegram_bot.group_link import handle_link_group


def _make_update(chat_id: int = -1001234567890, chat_type: str = "supergroup"):
    update = MagicMock()
    update.effective_chat = MagicMock(id=chat_id, type=chat_type, title="Test Group")
    update.effective_user = MagicMock(id=987654321)
    update.message = AsyncMock()
    return update


def _make_context(token: str | None):
    ctx = MagicMock()
    ctx.args = [token] if token else []
    ctx.bot = MagicMock()
    return ctx


async def _run(handler_coro):
    """Await coroutine and swallow any outer Task wrapper."""
    return await handler_coro


@pytest.mark.asyncio
async def test_link_group_rejects_private_chat():
    update = _make_update(chat_type="private")
    ctx = _make_context("some-token")

    await handle_link_group(update, ctx)

    update.message.reply_text.assert_called_once()
    assert "group" in update.message.reply_text.call_args.args[0].lower()


@pytest.mark.asyncio
async def test_link_group_no_args_shows_usage():
    update = _make_update()
    ctx = _make_context(None)

    await handle_link_group(update, ctx)

    update.message.reply_text.assert_called_once()
    assert "Cách dùng" in update.message.reply_text.call_args.args[0]


@pytest.mark.asyncio
async def test_link_group_rejects_non_admin():
    update = _make_update()
    ctx = _make_context("valid-token")
    ctx.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.MEMBER)
    )

    await handle_link_group(update, ctx)

    update.message.reply_text.assert_called_once()
    assert "admin" in update.message.reply_text.call_args.args[0].lower()


@pytest.mark.asyncio
async def test_link_group_rejects_unknown_token():
    update = _make_update()
    ctx = _make_context("does-not-exist")
    ctx.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.ADMINISTRATOR)
    )

    fake_db = AsyncMock()
    fake_db.scalar = AsyncMock(return_value=None)  # token lookup miss

    with patch("courtpay_agents.telegram_bot.group_link.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_link_group(update, ctx)

    update.message.reply_text.assert_called_once()
    assert "không hợp lệ" in update.message.reply_text.call_args.args[0]


@pytest.mark.asyncio
async def test_link_group_rejects_used_token():
    update = _make_update()
    ctx = _make_context("used-token")
    ctx.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.OWNER)
    )

    used_token = MagicMock(spec=TenantGroupLinkToken)
    used_token.used_at = datetime.now(timezone.utc)
    used_token.expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    used_token.tenant_id = uuid.uuid4()

    fake_db = AsyncMock()
    fake_db.scalar = AsyncMock(return_value=used_token)

    with patch("courtpay_agents.telegram_bot.group_link.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_link_group(update, ctx)

    update.message.reply_text.assert_called_once()
    assert "không hợp lệ" in update.message.reply_text.call_args.args[0]


@pytest.mark.asyncio
async def test_link_group_rejects_expired_token():
    update = _make_update()
    ctx = _make_context("expired-token")
    ctx.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.ADMINISTRATOR)
    )

    expired = MagicMock(spec=TenantGroupLinkToken)
    expired.used_at = None
    expired.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    expired.tenant_id = uuid.uuid4()

    fake_db = AsyncMock()
    fake_db.scalar = AsyncMock(return_value=expired)

    with patch("courtpay_agents.telegram_bot.group_link.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_link_group(update, ctx)

    update.message.reply_text.assert_called_once()
    assert "hết hạn" in update.message.reply_text.call_args.args[0]


@pytest.mark.asyncio
async def test_link_group_rejects_cross_tenant_squat():
    update = _make_update()
    ctx = _make_context("valid-token")
    ctx.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.ADMINISTRATOR)
    )

    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()

    valid_token = MagicMock(spec=TenantGroupLinkToken)
    valid_token.used_at = None
    valid_token.expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    valid_token.tenant_id = tenant_a
    valid_token.created_by_user_id = uuid.uuid4()

    squat_row = MagicMock(spec=TenantTelegramGroup)
    squat_row.tenant_id = tenant_b  # different tenant

    fake_db = AsyncMock()
    # First scalar: token lookup -> valid. Second scalar: squat check -> squat.
    fake_db.scalar = AsyncMock(side_effect=[valid_token, squat_row])

    with patch("courtpay_agents.telegram_bot.group_link.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_link_group(update, ctx)

    update.message.reply_text.assert_called_once()
    assert "tenant khác" in update.message.reply_text.call_args.args[0]


@pytest.mark.asyncio
async def test_link_group_creates_new_row_when_not_existing():
    update = _make_update()
    ctx = _make_context("valid-token")
    ctx.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.OWNER)
    )

    tenant_id = uuid.uuid4()

    valid_token = MagicMock(spec=TenantGroupLinkToken)
    valid_token.used_at = None
    valid_token.expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    valid_token.tenant_id = tenant_id
    valid_token.created_by_user_id = uuid.uuid4()

    fake_db = AsyncMock()
    # 1. token lookup, 2. squat check (None), 3. existing row check (None)
    fake_db.scalar = AsyncMock(side_effect=[valid_token, None, None])
    fake_db.add = MagicMock()
    fake_db.commit = AsyncMock()

    with patch("courtpay_agents.telegram_bot.group_link.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_link_group(update, ctx)

    fake_db.add.assert_called_once()
    added = fake_db.add.call_args.args[0]
    assert isinstance(added, TenantTelegramGroup)
    assert added.tenant_id == tenant_id
    assert added.telegram_chat_id == str(update.effective_chat.id)
    assert valid_token.used_at is not None
    update.message.reply_text.assert_called_once()
    assert "đã liên kết" in update.message.reply_text.call_args.args[0]


@pytest.mark.asyncio
async def test_link_group_upserts_existing_row():
    update = _make_update()
    ctx = _make_context("valid-token")
    ctx.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.ADMINISTRATOR)
    )

    tenant_id = uuid.uuid4()
    chat_id = str(update.effective_chat.id)

    valid_token = MagicMock(spec=TenantGroupLinkToken)
    valid_token.used_at = None
    valid_token.expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    valid_token.tenant_id = tenant_id
    valid_token.created_by_user_id = uuid.uuid4()

    existing = MagicMock(spec=TenantTelegramGroup)
    existing.tenant_id = tenant_id
    existing.telegram_chat_id = chat_id
    existing.telegram_chat_title = "Old Title"
    existing.linked_at = datetime(2020, 1, 1, tzinfo=timezone.utc)

    fake_db = AsyncMock()
    # 1. token lookup, 2. squat check (None), 3. existing row
    fake_db.scalar = AsyncMock(side_effect=[valid_token, None, existing])
    fake_db.add = MagicMock()
    fake_db.commit = AsyncMock()

    with patch("courtpay_agents.telegram_bot.group_link.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_link_group(update, ctx)

    fake_db.add.assert_not_called()
    assert existing.telegram_chat_title == update.effective_chat.title
    assert existing.linked_at.year >= 2026
    assert valid_token.used_at is not None


# ─────────────────────────── helpers ───────────────────────────


async def _async_iter(items):
    for item in items:
        yield item
