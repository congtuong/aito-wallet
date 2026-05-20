import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import httpx

from app.models.tenant_member import TenantMember
from app.models.agents import TelegramLink
from app.services.notifications.protocols import NotificationChannel
from app.services.notifications.composite import CompositeNotificationChannel
from app.services.notifications.telegram import TelegramChannel


@pytest.mark.asyncio
async def test_composite_channel_success():
    """CompositeNotificationChannel successfully broadcasts to all registered channels."""
    member_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    mock_channel1 = AsyncMock(spec=NotificationChannel)
    mock_channel2 = AsyncMock(spec=NotificationChannel)

    mock_channel1.send.return_value = uuid.uuid4()  # E.g. InApp DB ID
    mock_channel2.send.return_value = None

    composite = CompositeNotificationChannel([mock_channel1, mock_channel2])

    db_id = await composite.send(
        member_id=member_id,
        title="Test",
        message="Message",
        tenant_id=tenant_id,
        type="test_type",
        notif_metadata={"key": "val"},
    )

    assert db_id is not None
    mock_channel1.send.assert_called_once_with(
        member_id, "Test", "Message", tenant_id, "test_type", {"key": "val"}
    )
    mock_channel2.send.assert_called_once_with(
        member_id, "Test", "Message", tenant_id, "test_type", {"key": "val"}
    )


@pytest.mark.asyncio
async def test_composite_channel_graceful_failures():
    """If one channel fails and raises an exception, other channels still complete."""
    member_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    mock_channel_fail = AsyncMock(spec=NotificationChannel)
    mock_channel_fail.send.side_effect = RuntimeError("Slack API Down")

    mock_channel_success = AsyncMock(spec=NotificationChannel)
    mock_channel_success.send.return_value = None

    composite = CompositeNotificationChannel([mock_channel_fail, mock_channel_success])

    # Should not raise exception
    await composite.send(
        member_id=member_id,
        title="Test",
        message="Message",
        tenant_id=tenant_id,
        type="test_type",
    )

    mock_channel_fail.send.assert_called_once()
    mock_channel_success.send.assert_called_once()


@pytest.mark.asyncio
async def test_telegram_channel_skips_when_no_token():
    """TelegramChannel skips sending if TELEGRAM_BOT_TOKEN is not configured."""
    session = AsyncMock()
    member_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    with patch("app.config.settings.TELEGRAM_BOT_TOKEN", None):
        channel = TelegramChannel(session)
        result = await channel.send(
            member_id=member_id,
            title="Test",
            message="Msg",
            tenant_id=tenant_id,
            type="test",
        )
        assert result is None
        session.execute.assert_not_called()


@pytest.mark.asyncio
async def test_telegram_channel_skips_when_no_telegram_link(db_session):
    """TelegramChannel skips sending if debtor member is not linked to Telegram."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    user_id = uuid.uuid4()

    # Member with user_id
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="Debtor Member",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()

    with patch("app.config.settings.TELEGRAM_BOT_TOKEN", "mock-token"):
        channel = TelegramChannel(db_session)
        result = await channel.send(
            member_id=member_id,
            title="Test",
            message="Msg",
            tenant_id=tenant_id,
            type="test",
        )
        assert result is None


@pytest.mark.asyncio
async def test_telegram_channel_sends_successfully(db_session):
    """TelegramChannel calls Telegram API when token and TelegramLink exist."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    user_id = uuid.uuid4()

    # Create member
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="Linked Debtor",
        balance=0,
    )
    # Create Telegram link
    link = TelegramLink(
        user_id=user_id,
        telegram_chat_id="12345678",
        telegram_user_id="87654321",
    )

    db_session.add(member)
    db_session.add(link)
    await db_session.flush()

    with patch("app.config.settings.TELEGRAM_BOT_TOKEN", "mock-bot-token"):
        channel = TelegramChannel(db_session)

        # Mock httpx POST request
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            result = await channel.send(
                member_id=member_id,
                title="Yêu cầu thanh toán mới",
                message="Bạn có dư nợ 100,000 VND",
                tenant_id=tenant_id,
                type="debt_transfer_created",
            )

            assert result is None
            mock_post.assert_called_once()

            # Verify request URL and payload structure
            call_url = mock_post.call_args[0][0]
            call_json = mock_post.call_args[1]["json"]

            assert "https://api.telegram.org/botmock-bot-token/sendMessage" == call_url
            assert "12345678" == call_json["chat_id"]
            assert "HTML" == call_json["parse_mode"]
            assert "Yêu cầu thanh toán mới" in call_json["text"]
            assert "Bạn có dư nợ 100,000 VND" in call_json["text"]
