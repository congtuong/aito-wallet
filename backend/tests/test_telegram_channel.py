"""Tests for TelegramChannel — direct-message notification channel."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.models.tenant_member import TenantMember
from app.models.agents import TelegramLink


@pytest.mark.asyncio
async def test_returns_none_when_bot_token_missing():
    """Without TELEGRAM_BOT_TOKEN the channel short-circuits."""
    from app.services.notifications.telegram import TelegramChannel

    with patch("app.config.settings.TELEGRAM_BOT_TOKEN", None):
        channel = TelegramChannel(AsyncMock())
        result = await channel.send(
            member_id=uuid.uuid4(),
            title="T",
            message="M",
            tenant_id=uuid.uuid4(),
            type="x",
        )
    assert result is None


@pytest.mark.asyncio
async def test_returns_none_when_member_missing(db_session):
    """No TenantMember → channel skips without sending."""
    from app.services.notifications.telegram import TelegramChannel

    with patch("app.config.settings.TELEGRAM_BOT_TOKEN", "tok"):
        channel = TelegramChannel(db_session)
        result = await channel.send(
            member_id=uuid.uuid4(),
            title="T",
            message="M",
            tenant_id=uuid.uuid4(),
            type="x",
        )
    assert result is None


@pytest.mark.asyncio
async def test_returns_none_when_no_telegram_link(db_session):
    """Member without a TelegramLink skips."""
    from app.services.notifications.telegram import TelegramChannel

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="NoTg",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()

    with patch("app.config.settings.TELEGRAM_BOT_TOKEN", "tok"):
        channel = TelegramChannel(db_session)
        result = await channel.send(
            member_id=member_id,
            title="T",
            message="M",
            tenant_id=tenant_id,
            type="x",
        )
    assert result is None


@pytest.mark.asyncio
async def test_includes_share_amount_and_bank_details_in_text(db_session):
    """Telegram message includes share amount + bank details when provided."""
    from app.services.notifications.telegram import TelegramChannel

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="Player",
        balance=0,
    )
    db_session.add(member)
    link = TelegramLink(
        user_id=user_id,
        telegram_chat_id="chat-1",
        telegram_user_id="user-1",
    )
    db_session.add(link)
    await db_session.flush()

    mock_response = MagicMock(spec=httpx.Response)
    mock_response.status_code = 200

    bank_details = {
        "bank_bin": "970436",
        "bank_short_name": "VCB",
        "bank_account_number": "1234567890",
        "bank_account_name": "PAYER NAME",
    }

    with (
        patch("app.config.settings.TELEGRAM_BOT_TOKEN", "tok"),
        patch("app.config.settings.FRONTEND_URL", "https://app.example.com"),
        patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post,
    ):
        mock_post.return_value = mock_response
        channel = TelegramChannel(db_session)
        await channel.send(
            member_id=member_id,
            title="Bill due",
            message="Bạn cần thanh toán",
            tenant_id=tenant_id,
            type="cash_out_closed",
            notif_metadata={
                "share_amount": 50000,
                "cash_out_id": str(uuid.uuid4()),
                "bank_details": bank_details,
            },
        )

    mock_post.assert_called_once()
    text = mock_post.call_args[1]["json"]["text"]
    for needle in ("50,000", "970436", "1234567890", "PAYER NAME"):
        assert needle in text, f"missing {needle} in telegram text: {text!r}"
    assert "https://app.example.com/t/" in text


@pytest.mark.asyncio
async def test_swallows_post_exception(db_session):
    """httpx failure is logged and never raised."""
    from app.services.notifications.telegram import TelegramChannel

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="Player",
        balance=0,
    )
    db_session.add(member)
    link = TelegramLink(
        user_id=user_id,
        telegram_chat_id="chat-1",
        telegram_user_id="user-1",
    )
    db_session.add(link)
    await db_session.flush()

    with (
        patch("app.config.settings.TELEGRAM_BOT_TOKEN", "tok"),
        patch(
            "httpx.AsyncClient.post",
            new_callable=AsyncMock,
            side_effect=RuntimeError("net down"),
        ),
    ):
        channel = TelegramChannel(db_session)
        # Should not raise
        await channel.send(
            member_id=member_id,
            title="T",
            message="M",
            tenant_id=tenant_id,
            type="x",
        )
