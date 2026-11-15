"""Per-user notification channel preferences.

In-app is always present. Telegram/email entries exist only when the user kept
the channel on and the transport can reach the account; the worker re-checks
the preference so a channel turned off during retry backoff is never sent.
"""

import uuid

import pytest
from sqlalchemy import select

from courtpay.models.agents import TelegramLink
from courtpay.models.bank_config import BankConfig
from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.notifications.dispatchers import TelegramDispatcher
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.services.notifications.worker import _process_one
from tests.support import link_member_account, reachable_channels


async def _bare_member(db_session, tenant_id, member_id, name):
    db_session.add(
        TenantMember(
            id=member_id,
            tenant_id=tenant_id,
            name=name,
            balance=0,
        )
    )
    await db_session.flush()


async def _close_cash_out(service, cash_out):
    current = await service.get_with_participants(cash_out.id)
    for member_id in current.voter_ids:
        current = await service.get_with_participants(cash_out.id)
        if current.status != "pending_approval":
            break
        current = await service.cast_vote(cash_out.id, member_id, "approve")
    return await service.get_with_participants(cash_out.id)


# --- outbox channel selection ------------------------------------------------


@pytest.mark.asyncio
async def test_ghost_member_gets_in_app_only(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    await _bare_member(db_session, tenant_id, member_id, "Ghost")

    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="cash_out_closed",
        title="T",
        message="M",
        notif_metadata={"share_amount": 1000, "cash_out_id": str(uuid.uuid4())},
        channels=("in_app", "telegram", "email"),
    )

    assert list(notif.delivery_status.keys()) == ["in_app"]


@pytest.mark.asyncio
async def test_disabled_telegram_is_not_enqueued(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    await link_member_account(
        db_session,
        tenant_id=tenant_id,
        member_id=member_id,
        name="Member",
        notify_telegram=False,
    )

    with reachable_channels():
        notif = await NotificationOutbox(db_session).enqueue(
            tenant_id=tenant_id,
            member_id=member_id,
            type="cash_out_closed",
            title="T",
            message="M",
            notif_metadata={"share_amount": 1000, "cash_out_id": str(uuid.uuid4())},
            channels=("in_app", "telegram", "email"),
        )

    assert "telegram" not in notif.delivery_status
    assert "email" in notif.delivery_status


@pytest.mark.asyncio
async def test_unlinked_telegram_is_not_enqueued(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    await link_member_account(
        db_session,
        tenant_id=tenant_id,
        member_id=member_id,
        name="Member",
        telegram_chat_id=None,
    )

    with reachable_channels():
        notif = await NotificationOutbox(db_session).enqueue(
            tenant_id=tenant_id,
            member_id=member_id,
            type="cash_out_closed",
            title="T",
            message="M",
            notif_metadata={"share_amount": 1000, "cash_out_id": str(uuid.uuid4())},
            channels=("in_app", "telegram", "email"),
        )

    assert "telegram" not in notif.delivery_status
    assert "email" in notif.delivery_status


@pytest.mark.asyncio
async def test_disabled_email_is_not_enqueued(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    await link_member_account(
        db_session,
        tenant_id=tenant_id,
        member_id=member_id,
        name="Member",
        notify_email=False,
    )

    with reachable_channels():
        notif = await NotificationOutbox(db_session).enqueue(
            tenant_id=tenant_id,
            member_id=member_id,
            type="cash_out_closed",
            title="T",
            message="M",
            notif_metadata={"share_amount": 1000, "cash_out_id": str(uuid.uuid4())},
            channels=("in_app", "telegram", "email"),
        )

    assert "email" not in notif.delivery_status
    assert "telegram" in notif.delivery_status


@pytest.mark.asyncio
async def test_two_telegram_links_do_not_abort_create_or_close(db_session):
    """A user may link more than one Telegram account.

    The old lookup used ``scalar_one_or_none()`` on ``user_id``; a second link
    raised ``MultipleResultsFound`` inside ``enqueue`` and rolled back the whole
    expense transaction. The business row and its mandatory in-app
    notification must both survive.
    """
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    payer_user, _payer = await link_member_account(
        db_session, tenant_id=tenant_id, member_id=paid_by, name="Payer"
    )
    db_session.add(
        TelegramLink(
            user_id=payer_user.id,
            telegram_chat_id="999",
            telegram_user_id="second-telegram-account",
        )
    )
    await _bare_member(db_session, tenant_id, debtor, "Debtor")
    await db_session.flush()

    service = CashOutService(db_session)
    with reachable_channels():
        cash_out = await service.create(
            tenant_id=tenant_id,
            created_by=paid_by,
            paid_by=paid_by,
            title="Court booking",
            category="court",
            line_items_data=[
                {
                    "description": "Court 1",
                    "quantity": 1,
                    "unit_price": 100000,
                    "discount_amount": 0,
                    "participant_ids": [paid_by, debtor],
                }
            ],
        )
        await _close_cash_out(service, cash_out)

    created = (
        await db_session.execute(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == paid_by,
                Notification.type == "cash_out_created",
            )
        )
    ).scalar_one()
    assert "in_app" in created.delivery_status
    assert "telegram" in created.delivery_status

    with reachable_channels():
        target = await TelegramDispatcher(db_session).prepare(created)
    assert target.chat_id in {"123456", "999"}

    closed = (
        await db_session.execute(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == debtor,
                Notification.type == "cash_out_closed",
            )
        )
    ).scalar_one()
    assert "in_app" in closed.delivery_status


# --- worker re-check ---------------------------------------------------------


@pytest.mark.asyncio
async def test_worker_skips_channel_disabled_after_enqueue(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    user, _member = await link_member_account(
        db_session, tenant_id=tenant_id, member_id=member_id, name="Member"
    )

    with reachable_channels():
        notif = await NotificationOutbox(db_session).enqueue(
            tenant_id=tenant_id,
            member_id=member_id,
            type="cash_out_closed",
            title="T",
            message="M",
            notif_metadata={"share_amount": 1000, "cash_out_id": str(uuid.uuid4())},
            channels=("in_app", "telegram"),
        )
    assert "telegram" in notif.delivery_status

    # The user turns Telegram off while the row is still pending.
    user.notify_telegram = False
    await db_session.flush()

    outbox = NotificationOutbox(db_session)
    await _process_one(db_session, outbox, notif)
    await db_session.refresh(notif)

    assert notif.delivery_status["in_app"]["status"] == "sent"
    assert notif.delivery_status["telegram"]["status"] == "skipped"
    assert notif.delivery_status["telegram"]["attempts"] == 0
    assert (
        notif.delivery_status["telegram"]["last_error"] == "disabled_by_user_preference"
    )


# --- profile API -------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_and_patch_notification_preferences(async_client, auth_headers):
    response = await async_client.get(
        "/api/auth/me/notification-preferences", headers=auth_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["in_app"] is True
    assert body["telegram"] is True
    assert body["email"] is True
    assert body["telegram_linked"] is False

    response = await async_client.patch(
        "/api/auth/me/notification-preferences",
        headers=auth_headers,
        json={"telegram": False, "email": False},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["in_app"] is True
    assert body["telegram"] is False
    assert body["email"] is False

    response = await async_client.get(
        "/api/auth/me/notification-preferences", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["telegram"] is False


# --- bank resolution: personal bank is configuration ------------------------


@pytest.mark.asyncio
async def test_close_notification_uses_payer_personal_bank_without_default(
    db_session,
):
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    payer_user, _payer = await link_member_account(
        db_session, tenant_id=tenant_id, member_id=paid_by, name="Payer"
    )
    payer_user.bank_bin = "970436"
    payer_user.bank_account_number = "1234567890"
    payer_user.bank_account_name = "PAYER NAME"
    await _bare_member(db_session, tenant_id, debtor, "Debtor")
    await db_session.flush()

    service = CashOutService(db_session)
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Court booking",
        category="court",
        line_items_data=[
            {
                "description": "Court 1",
                "quantity": 1,
                "unit_price": 100000,
                "discount_amount": 0,
                "participant_ids": [paid_by, debtor],
            }
        ],
    )
    await _close_cash_out(service, cash_out)

    notif = (
        await db_session.execute(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == debtor,
                Notification.type == "cash_out_closed",
            )
        )
    ).scalar_one()

    assert notif.notif_metadata["bank_details"]["bank_account_number"] == "1234567890"
    assert notif.notif_metadata["bank_details"]["bank_account_name"] == "PAYER NAME"
    assert "qr_payload" in notif.notif_metadata
    assert notif.notif_metadata["transfer_content"].startswith("BM")


@pytest.mark.asyncio
async def test_close_notification_uses_non_default_tenant_config(db_session):
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    await _bare_member(db_session, tenant_id, paid_by, "Payer")
    await _bare_member(db_session, tenant_id, debtor, "Debtor")
    db_session.add(
        BankConfig(
            tenant_id=tenant_id,
            bank_bin="970436",
            bank_name="VCB",
            bank_short_name="VCB",
            bank_account_number="111222333",
            bank_account_name="TENANT ACCOUNT",
            is_default=False,
        )
    )
    await db_session.flush()

    service = CashOutService(db_session)
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Court booking",
        category="court",
        line_items_data=[
            {
                "description": "Court 1",
                "quantity": 1,
                "unit_price": 100000,
                "discount_amount": 0,
                "participant_ids": [paid_by, debtor],
            }
        ],
    )
    await _close_cash_out(service, cash_out)

    notif = (
        await db_session.execute(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == debtor,
                Notification.type == "cash_out_closed",
            )
        )
    ).scalar_one()

    assert notif.notif_metadata["bank_details"]["bank_account_number"] == "111222333"
    assert "qr_payload" in notif.notif_metadata


@pytest.mark.asyncio
async def test_close_skips_zero_share_participants(db_session):
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    zero = uuid.uuid4()
    await _bare_member(db_session, tenant_id, paid_by, "Payer")
    await _bare_member(db_session, tenant_id, debtor, "Debtor")
    await _bare_member(db_session, tenant_id, zero, "Zero")

    service = CashOutService(db_session)
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Rounding",
        category="court",
        line_items_data=[
            {
                "description": "Tiny charge",
                "quantity": 1,
                "unit_price": 2,
                "discount_amount": 0,
                "participant_ids": [paid_by, debtor, zero],
            }
        ],
    )
    await _close_cash_out(service, cash_out)

    rows = list(
        (
            await db_session.execute(
                select(Notification).where(
                    Notification.tenant_id == tenant_id,
                    Notification.type == "cash_out_closed",
                )
            )
        )
        .scalars()
        .all()
    )
    member_ids = {row.member_id for row in rows}
    assert zero not in member_ids
    assert all((row.notif_metadata or {}).get("share_amount", 0) > 0 for row in rows)


@pytest.mark.asyncio
async def test_close_notification_without_any_bank_source_has_no_qr(db_session):
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    await _bare_member(db_session, tenant_id, paid_by, "Payer")
    await _bare_member(db_session, tenant_id, debtor, "Debtor")

    service = CashOutService(db_session)
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Court booking",
        category="court",
        line_items_data=[
            {
                "description": "Court 1",
                "quantity": 1,
                "unit_price": 100000,
                "discount_amount": 0,
                "participant_ids": [paid_by, debtor],
            }
        ],
    )
    await _close_cash_out(service, cash_out)

    notif = (
        await db_session.execute(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == debtor,
                Notification.type == "cash_out_closed",
            )
        )
    ).scalar_one()

    assert "qr_payload" not in notif.notif_metadata
    assert notif.notif_metadata["share_amount"] == 50000
