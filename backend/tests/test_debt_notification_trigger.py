import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import httpx

from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.models.notification import Notification
from app.models.agents import TelegramLink
from app.services.transfers.service import TransferService


@pytest.mark.asyncio
async def test_pending_transfer_creation_triggers_notifications(db_session):
    """Creating a pending P2P transfer triggers in-app and Telegram notifications with correct batch details."""
    tenant_id = uuid.uuid4()
    from_member_id = uuid.uuid4()
    to_member_id = uuid.uuid4()
    user_id = uuid.uuid4()

    # Create members
    debtor = TenantMember(
        id=from_member_id,
        tenant_id=tenant_id,
        user_id=user_id,
        name="Debtor John",
        balance=0,
        joined_at=datetime.now(),
    )
    creditor = TenantMember(
        id=to_member_id,
        tenant_id=tenant_id,
        name="Creditor Alice",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([debtor, creditor])

    # Link Telegram for debtor
    tg_link = TelegramLink(
        user_id=user_id,
        telegram_chat_id="99988877",
        telegram_user_id="11122233",
    )
    db_session.add(tg_link)
    await db_session.flush()

    with patch("app.config.settings.TELEGRAM_BOT_TOKEN", "test-bot-token"):
        # Mock httpx response to Telegram Bot API
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            service = TransferService(db_session)

            # This should create the transfer, trigger the composite notification,
            # and call the Telegram and In-App channels.
            transfer = await service.create(
                tenant_id=tenant_id,
                cash_out_id=None,
                from_id=from_member_id,
                to_id=to_member_id,
                amount=75_000,
                description="Dinner share",
                created_by=to_member_id,
                status="pending",
            )

            # Assert transfer was successfully created
            assert transfer.id is not None
            assert transfer.status == "pending"
            assert transfer.amount == 75_000

            # 1. Assert In-App notification was saved in DB
            from sqlalchemy import select
            stmt = select(Notification).where(
                Notification.member_id == from_member_id,
                Notification.type == "debt_transfer_created",
            )
            result = await db_session.execute(stmt)
            notifications = list(result.scalars().all())

            assert len(notifications) == 1
            notif = notifications[0]
            assert "Dinner share" in notif.message
            assert "75,000" in notif.message
            assert notif.title == "Khoản nợ mới cần tất toán"

            # 2. Assert Telegram call was dispatched with the deep link and batch total
            mock_post.assert_called_once()
            call_url = mock_post.call_args[0][0]
            call_json = mock_post.call_args[1]["json"]

            assert "https://api.telegram.org/bottest-bot-token/sendMessage" == call_url
            assert "99988877" == call_json["chat_id"]
            assert "HTML" == call_json["parse_mode"]
            assert "Debtor John" in call_json["text"]
            assert "75,000" in call_json["text"]
            assert "Dinner share" in call_json["text"]
            assert "/debts" in call_json["text"]
