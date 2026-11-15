"""Where a cash-out notification actually lands.

The outbox row count is not the contract: the contract is *which mailbox and
which chat* receives the message. One member must never receive another
member's share, and a bill must not fan out to the whole tenant.
"""

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy import select

from courtpay.models.agents import TelegramLink
from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.notifications.worker import process_notification_outbox


async def _linked_member(db_session, tenant_id, name, email, chat_id):
    """A member with an account and a Telegram DM chat."""
    user = User(id=uuid.uuid4(), email=email, password_hash="x", name=name)
    db_session.add(user)
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=user.id,
        name=name,
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)
    db_session.add(
        TelegramLink(
            id=uuid.uuid4(),
            user_id=user.id,
            telegram_chat_id=chat_id,
            telegram_user_id=f"tg-{name}",
        )
    )
    await db_session.flush()
    return member


async def _drain_outbox(db_session, sent: list, mail: list) -> None:
    """Run one worker tick with both transports captured."""

    async def fake_post(self, url, json=None, **kwargs):
        sent.append((json["chat_id"], json["text"], json.get("reply_markup")))
        return httpx.Response(200, request=httpx.Request("POST", url))

    def fake_send(message):
        mail.append((message["To"], message["Subject"]))

    with (
        patch("courtpay.services.notifications.worker.async_session") as session_cm,
        patch(
            "courtpay.services.notifications.dispatchers.httpx.AsyncClient.post",
            fake_post,
        ),
        patch(
            "courtpay.services.notifications.dispatchers.send_email_blocking",
            fake_send,
        ),
        patch("courtpay.config.settings.TELEGRAM_BOT_TOKEN", "tok"),
        patch("courtpay.config.settings.EMAIL_ENABLED", True),
        patch("courtpay.config.settings.SMTP_HOST", "smtp.example"),
        patch("courtpay.config.settings.EMAIL_FROM", "noreply@courtpay.test"),
    ):
        session_cm.return_value.__aenter__ = AsyncMock(return_value=db_session)
        session_cm.return_value.__aexit__ = AsyncMock(return_value=None)
        await process_notification_outbox(ctx={})


@pytest.mark.asyncio
async def test_approval_delivered_to_each_voter_only(db_session):
    """Every voter gets exactly one approval message, at their own chat/email.

    The payer created the bill, so the payer also gets the "Hóa đơn mới" row;
    nobody receives another member's share.
    """
    tenant_id = uuid.uuid4()
    payer = await _linked_member(db_session, tenant_id, "Owner", "owner@x.dev", "111")
    an = await _linked_member(db_session, tenant_id, "An", "an@x.dev", "222")
    binh = await _linked_member(db_session, tenant_id, "Binh", "binh@x.dev", "333")
    dung = await _linked_member(db_session, tenant_id, "Dung", "dung@x.dev", "444")

    service = CashOutService(db_session)
    # Channel availability is decided at enqueue time, so the transport config
    # must be in place before the cash-out is created — not only when the
    # worker drains the row.
    with (
        patch("courtpay.config.settings.TELEGRAM_BOT_TOKEN", "tok"),
        patch("courtpay.config.settings.EMAIL_ENABLED", True),
        patch("courtpay.config.settings.SMTP_HOST", "smtp.example"),
    ):
        await service.create(
            tenant_id=tenant_id,
            created_by=payer.id,
            paid_by=payer.id,
            title="Court booking",
            category="court",
            line_items_data=[
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 120_000,
                    "discount_amount": 0,
                    "participant_ids": [payer.id, an.id, binh.id, dung.id],
                }
            ],
        )

    rows = list(
        (
            await db_session.execute(
                select(Notification).where(
                    Notification.tenant_id == tenant_id,
                    Notification.type == "cash_out_approval",
                )
            )
        )
        .scalars()
        .all()
    )
    assert {row.member_id for row in rows} == {
        payer.id,
        an.id,
        binh.id,
        dung.id,
    }

    sent: list[tuple[str, str, dict | None]] = []
    mail: list[tuple[str, str]] = []
    await _drain_outbox(db_session, sent, mail)

    approvals = [
        (chat, text) for chat, text, _markup in sent if "Xác nhận hóa đơn" in text
    ]
    assert sorted(chat for chat, _ in approvals) == ["111", "222", "333", "444"]

    by_chat = dict(approvals)
    assert "Chào An," in by_chat["222"]
    assert "Chào Binh," in by_chat["333"]
    assert "Chào Dung," in by_chat["444"]
    for chat_id, text in approvals:
        # 120.000 / 4 = 30.000 per voter — each message carries its own share.
        assert "30,000 VND" in text, chat_id

    approval_mail = [to for to, subject in mail if subject.startswith("Xác nhận")]
    assert sorted(approval_mail) == [
        "an@x.dev",
        "binh@x.dev",
        "dung@x.dev",
        "owner@x.dev",
    ]
    # The approval message carries the two action buttons; the created one does not.
    for chat, text, markup in sent:
        if "Xác nhận hóa đơn" in text:
            buttons = markup["inline_keyboard"]
            assert len(buttons) == 2
            assert all("/act/" in row[0]["url"] for row in buttons)
        elif "Hóa đơn mới" in text:
            assert markup is None

    # The owner's inbox holds the created row plus their own approval row —
    # never a second copy of somebody else's.
    owner_mail = [subject for to, subject in mail if to == "owner@x.dev"]
    assert sorted(owner_mail) == [
        "Hóa đơn mới: Court booking",
        "Xác nhận hóa đơn: Court booking",
    ]
