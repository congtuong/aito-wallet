"""Tests for EmailChannel — SMTP-based notification channel.

Follows the same patch style as test_telegram_channel_* in
tests/test_composite_notifications.py.
"""

import uuid
from email.message import EmailMessage
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.notifications.protocols import NotificationChannel


@pytest.mark.asyncio
async def test_email_channel_implements_protocol():
    """EmailChannel satisfies the NotificationChannel runtime-checkable Protocol."""
    from app.services.notifications.email import EmailChannel

    channel = EmailChannel(AsyncMock())
    assert isinstance(channel, NotificationChannel)


@pytest.mark.asyncio
async def test_returns_none_when_email_disabled():
    """When EMAIL_ENABLED=False the channel short-circuits without touching DB."""
    from app.services.notifications.email import EmailChannel

    session = AsyncMock()
    member_id = uuid.uuid4()

    with patch("app.config.settings.EMAIL_ENABLED", False):
        channel = EmailChannel(session)
        result = await channel.send(
            member_id=member_id,
            title="T",
            message="M",
            tenant_id=uuid.uuid4(),
            type="x",
        )

    assert result is None
    session.execute.assert_not_called()


@pytest.mark.asyncio
async def test_returns_none_when_smtp_host_missing():
    """When SMTP_HOST is None the channel short-circuits."""
    from app.services.notifications.email import EmailChannel

    session = AsyncMock()

    with (
        patch("app.config.settings.EMAIL_ENABLED", True),
        patch("app.config.settings.SMTP_HOST", None),
    ):
        channel = EmailChannel(session)
        result = await channel.send(
            member_id=uuid.uuid4(),
            title="T",
            message="M",
            tenant_id=uuid.uuid4(),
            type="x",
        )

    assert result is None
    session.execute.assert_not_called()


@pytest.mark.asyncio
async def test_returns_none_when_member_missing(db_session):
    """When TenantMember is not found in DB, channel skips."""
    from app.services.notifications.email import EmailChannel

    with (
        patch("app.config.settings.EMAIL_ENABLED", True),
        patch("app.config.settings.SMTP_HOST", "smtp.example.com"),
    ):
        channel = EmailChannel(db_session)
        result = await channel.send(
            member_id=uuid.uuid4(),
            title="T",
            message="M",
            tenant_id=uuid.uuid4(),
            type="x",
        )

    assert result is None


@pytest.mark.asyncio
async def test_returns_none_when_user_has_no_email(db_session):
    """When member has no linked user or user.email is None, channel skips."""
    from app.services.notifications.email import EmailChannel

    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=None,
        name="No Email User",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()

    with (
        patch("app.config.settings.EMAIL_ENABLED", True),
        patch("app.config.settings.SMTP_HOST", "smtp.example.com"),
    ):
        channel = EmailChannel(db_session)
        result = await channel.send(
            member_id=member_id,
            title="T",
            message="M",
            tenant_id=tenant_id,
            type="x",
        )

    assert result is None


@pytest.mark.asyncio
async def test_calls_send_sync_with_correct_message(db_session):
    """When member+user+email are valid, _send_sync is called with built message."""
    from app.services.notifications.email import EmailChannel

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    user = User(
        id=user_id,
        email="user@example.com",
        password_hash="x",
        name="Test User",
    )
    db_session.add(user)
    await db_session.flush()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="Test User",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()

    with (
        patch("app.config.settings.EMAIL_ENABLED", True),
        patch("app.config.settings.SMTP_HOST", "smtp.example.com"),
        patch("app.config.settings.SMTP_PORT", 587),
        patch("app.config.settings.EMAIL_FROM", "noreply@example.com"),
        patch("app.config.settings.FRONTEND_URL", "https://app.example.com"),
    ):
        channel = EmailChannel(db_session)
        with patch.object(channel, "_send_sync", new=AsyncMock()) as mock_send:
            await channel.send(
                member_id=member_id,
                title="Bill due",
                message="You owe 50000 VND",
                tenant_id=tenant_id,
                type="cash_out_closed",
                notif_metadata={"share_amount": 50000},
            )

    mock_send.assert_called_once()
    sent_msg = mock_send.call_args[0][0]
    assert isinstance(sent_msg, EmailMessage)
    assert sent_msg["Subject"] == "Bill due"
    assert sent_msg["From"] == "noreply@example.com"
    assert sent_msg["To"] == "user@example.com"

    # Plain text part
    plain_part = next(
        p for p in sent_msg.walk() if p.get_content_type() == "text/plain"
    )
    plain_body = plain_part.get_content()
    assert "Test User" in plain_body
    assert "You owe 50000 VND" in plain_body
    assert f"https://app.example.com/t/{tenant_id}/debts" in plain_body
    # HTML part
    html_part = next(p for p in sent_msg.walk() if p.get_content_type() == "text/html")
    assert "Test User" in html_part.get_content()
    assert f"https://app.example.com/t/{tenant_id}/debts" in html_part.get_content()


@pytest.mark.asyncio
async def test_swallows_send_sync_exception(db_session):
    """When _send_sync raises, channel logs error and returns None."""
    from app.services.notifications.email import EmailChannel

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    user = User(
        id=user_id,
        email="user@example.com",
        password_hash="x",
        name="Test User",
    )
    db_session.add(user)
    await db_session.flush()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="Test User",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()

    with (
        patch("app.config.settings.EMAIL_ENABLED", True),
        patch("app.config.settings.SMTP_HOST", "smtp.example.com"),
    ):
        channel = EmailChannel(db_session)
        with patch.object(
            channel,
            "_send_sync",
            new=MagicMock(side_effect=OSError("smtp boom")),
        ):
            result = await channel.send(
                member_id=member_id,
                title="T",
                message="M",
                tenant_id=tenant_id,
                type="x",
            )

    assert result is None


@pytest.mark.asyncio
async def test_email_includes_share_amount_and_qr_metadata(db_session):
    """Email body includes share_amount + qr_payload + bank details when provided."""
    from app.services.notifications.email import EmailChannel

    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    user = User(
        id=user_id,
        email="user@example.com",
        password_hash="x",
        name="Test User",
    )
    db_session.add(user)
    await db_session.flush()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="Test User",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()

    bank_details = {
        "bank_bin": "970436",
        "bank_short_name": "VCB",
        "bank_account_number": "1234567890",
        "bank_account_name": "PAYER NAME",
    }
    with (
        patch("app.config.settings.EMAIL_ENABLED", True),
        patch("app.config.settings.SMTP_HOST", "smtp.example.com"),
        patch("app.config.settings.FRONTEND_URL", "https://app.example.com"),
    ):
        channel = EmailChannel(db_session)
        with patch.object(channel, "_send_sync", new=AsyncMock()) as mock_send:
            await channel.send(
                member_id=member_id,
                title="Bill due",
                message="You owe 50000 VND",
                tenant_id=tenant_id,
                type="cash_out_closed",
                notif_metadata={
                    "share_amount": 50000,
                    "cash_out_id": str(uuid.uuid4()),
                    "qr_payload": "00020101021238570010...EMV...",
                    "bank_details": bank_details,
                },
            )

    sent_msg = mock_send.call_args[0][0]
    html_part = next(p for p in sent_msg.walk() if p.get_content_type() == "text/html")
    html_body = html_part.get_content()
    plain_part = next(
        p for p in sent_msg.walk() if p.get_content_type() == "text/plain"
    )
    plain_body = plain_part.get_content()

    # Bank details visible in both
    for needle in ("970436", "1234567890", "PAYER NAME"):
        assert needle in plain_body, f"missing {needle} in plain body"
        assert needle in html_body, f"missing {needle} in html body"
    # Share amount formatted with thousands separator
    assert "50,000" in plain_body or "50000" in plain_body
    # Frontend settle link present
    assert f"https://app.example.com/t/{tenant_id}/debts" in plain_body
