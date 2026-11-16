"""Tests for CashOutService notification dispatch (outbox path).

Phase 04 rewrite: notifications are written via NotificationOutbox.enqueue
inside the same TX as create/close — no queue, no worker hop.
"""

import re
import uuid
from unittest.mock import MagicMock

import pytest


async def _approve_to_close(service, cash_out):
    current = await service.get_with_participants(cash_out.id)
    for member_id in current.voter_ids:
        current = await service.get_with_participants(cash_out.id)
        if current.status != "pending_approval":
            break
        current = await service.cast_vote(cash_out.id, member_id, "approve")
    return await service.get_with_participants(cash_out.id)


from courtpay.models.bank_config import BankConfig
from courtpay.models.notification import Notification
from courtpay.models.transfer import Transfer
from courtpay.services.cash_outs.service import CashOutService
from sqlalchemy import select


async def _make_member(db_session, tenant_id, member_id, name):
    from datetime import datetime

    from courtpay.models.tenant_member import TenantMember

    db_session.add(
        TenantMember(
            id=member_id,
            tenant_id=tenant_id,
            name=name,
            balance=0,
            joined_at=datetime.now(),
        )
    )
    await db_session.flush()


# Older tests assumed a `queue` constructor arg. The new path drops it
# entirely; service still constructs without args.


def test_cash_out_service_constructs_without_queue():
    session = MagicMock()
    service = CashOutService(session)
    assert service.session is session


@pytest.mark.asyncio
async def test_create_writes_in_app_notification_to_paid_by(db_session):
    """create() enqueues a 'cash_out_created' notification via the outbox."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")

    service = CashOutService(db_session)
    await service.create(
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
                "participant_ids": [paid_by],
            }
        ],
    )

    stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.member_id == paid_by,
    )
    rows = list((await db_session.execute(stmt)).scalars().all())
    assert len(rows) == 1
    assert rows[0].type == "cash_out_created"
    assert "in_app" in rows[0].delivery_status


@pytest.mark.asyncio
async def test_close_writes_notification_per_debtor(db_session):
    """close() enqueues one 'cash_out_closed' notification per debtor."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor1 = uuid.uuid4()
    debtor2 = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor1, "Debtor1")
    await _make_member(db_session, tenant_id, debtor2, "Debtor2")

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
                "participant_ids": [paid_by, debtor1, debtor2],
            }
        ],
    )
    await _approve_to_close(service, cash_out)

    stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.type == "cash_out_closed",
    )
    rows = list((await db_session.execute(stmt)).scalars().all())
    member_ids = {r.member_id for r in rows}
    assert member_ids == {debtor1, debtor2}
    assert paid_by not in member_ids
    for r in rows:
        assert r.notif_metadata.get("share_amount") is not None


@pytest.mark.asyncio
async def test_close_notification_includes_share_qr_with_bank_config(db_session):
    """closed notifications carry a sepay-matching QR + bank details."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor, "Debtor")
    db_session.add(
        BankConfig(
            tenant_id=tenant_id,
            bank_bin="970436",
            bank_name="VCB",
            bank_short_name="VCB",
            bank_account_number="1234567890",
            bank_account_name="Test",
            is_default=True,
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
    await _approve_to_close(service, cash_out)

    stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.member_id == debtor,
        Notification.type == "cash_out_closed",
    )
    notif = (await db_session.execute(stmt)).scalar_one()
    bank_details = notif.notif_metadata["bank_details"]
    assert bank_details["bank_bin"] == "970436"
    assert bank_details["bank_account_number"] == "1234567890"
    assert "qr_payload" in notif.notif_metadata


@pytest.mark.asyncio
async def test_close_qr_survives_a_missing_account_holder_name(db_session):
    """Bank + account number alone must produce the payment QR.

    The profile form lets a user save those two without the holder name, and
    the VietQR payload emits no field for the name — requiring it dropped the
    QR from every close email and Telegram prompt.
    """
    from courtpay.auth.password import hash_password
    from courtpay.services.notifications.dispatchers import NotificationContent
    from courtpay.models.tenant_member import TenantMember
    from courtpay.models.user import User

    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()

    payer_user = User(
        email="payer@example.com",
        password_hash=hash_password("Pass123!"),
        name="Payer",
        bank_bin="970436",
        bank_account_number="1234567890",
    )
    db_session.add(payer_user)
    await db_session.flush()
    db_session.add(
        TenantMember(
            id=paid_by,
            tenant_id=tenant_id,
            user_id=payer_user.id,
            name="Payer",
            balance=0,
        )
    )
    await _make_member(db_session, tenant_id, debtor, "Debtor")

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
    await _approve_to_close(service, cash_out)

    notif = (
        await db_session.execute(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == debtor,
                Notification.type == "cash_out_closed",
            )
        )
    ).scalar_one()

    assert "qr_payload" in notif.notif_metadata
    assert notif.notif_metadata["bank_details"]["bank_account_number"] == "1234567890"
    assert notif.notif_metadata["bank_details"]["bank_account_name"] is None
    content = NotificationContent.from_notification(notif)
    assert content.qr_payload


@pytest.mark.asyncio
async def test_close_notification_without_bank_config_has_no_qr(db_session):
    """Without a default BankConfig, QR is omitted but share_amount still present."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor, "Debtor")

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
    await _approve_to_close(service, cash_out)

    stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.member_id == debtor,
        Notification.type == "cash_out_closed",
    )
    notif = (await db_session.execute(stmt)).scalar_one()
    assert "qr_payload" not in notif.notif_metadata
    assert "share_amount" in notif.notif_metadata


def _three_line_items(paid_by, *debtors):
    """Three separate charges shared by the same group."""
    return [
        {
            "description": description,
            "quantity": 1,
            "unit_price": 90000,
            "discount_amount": 0,
            "participant_ids": [paid_by, *debtors],
        }
        for description in ("Court", "Shuttles", "Water")
    ]


@pytest.mark.asyncio
async def test_close_notifies_debtor_once_for_multi_line_bill(db_session):
    """A three-line bill notifies each debtor once, not once per line item.

    Debt is created per split, so the close used to send one Telegram message
    per line item — three "Khoản nợ mới cần tất toán" DMs, each with a larger
    running total, for a single expense.
    """
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    other = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor, "Debtor")
    await _make_member(db_session, tenant_id, other, "Other")

    service = CashOutService(db_session)
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Court booking",
        category="court",
        line_items_data=_three_line_items(paid_by, debtor, other),
    )
    await _approve_to_close(service, cash_out)

    stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.member_id == debtor,
        Notification.type == "debt_transfer_created",
    )
    assert list((await db_session.execute(stmt)).scalars().all()) == []

    closed_stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.member_id == debtor,
        Notification.type == "cash_out_closed",
    )
    closed = list((await db_session.execute(closed_stmt)).scalars().all())
    assert len(closed) == 1
    assert closed[0].notif_metadata["share_amount"] == 90000

    # The batches the close reconciles stay silent: the payer (creditor) is
    # never told what each debtor owes.
    settlement_stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.type == "settlement_created",
    )
    assert list((await db_session.execute(settlement_stmt)).scalars().all()) == []


@pytest.mark.asyncio
async def test_payer_handover_notifies_each_debtor_once(db_session):
    """Handing a closed bill to a new payer sends one debt DM per debtor."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    other = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor, "Debtor")
    await _make_member(db_session, tenant_id, other, "Other")

    service = CashOutService(db_session)
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Court booking",
        category="court",
        line_items_data=_three_line_items(paid_by, debtor, other),
    )
    await _approve_to_close(service, cash_out)

    await service.transfer_ownership(cash_out.id, paid_by, debtor)

    stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.type == "debt_transfer_created",
    )
    rows = list((await db_session.execute(stmt)).scalars().all())
    per_member: dict = {}
    for row in rows:
        per_member.setdefault(row.member_id, []).append(row)
    # Both remaining debtors were told once each — not once per line item.
    assert set(per_member) == {paid_by, other}
    assert all(len(v) == 1 for v in per_member.values())


@pytest.mark.asyncio
async def test_cosmetic_edit_of_closed_bill_skips_debt_notification(db_session):
    """Renaming a closed bill re-syncs transfers silently.

    The edit form always submits the line items, so a title fix rebuilds the
    splits and re-creates the settlement transfers. That must not tell anyone
    they owe a "new" debt that is identical to the old one.
    """
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    other = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor, "Debtor")
    await _make_member(db_session, tenant_id, other, "Other")

    service = CashOutService(db_session)
    line_items = _three_line_items(paid_by, debtor, other)
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Court booking",
        category="court",
        line_items_data=line_items,
    )
    await _approve_to_close(service, cash_out)

    await service.update(
        cash_out.id,
        actor_member_id=paid_by,
        title="Court booking (fixed)",
        line_items_data=line_items,
    )

    debt_stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.type == "debt_transfer_created",
    )
    closed_stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.type == "cash_out_closed",
    )
    assert list((await db_session.execute(debt_stmt)).scalars().all()) == []
    assert len(list((await db_session.execute(closed_stmt)).scalars().all())) == 2


@pytest.mark.asyncio
async def test_ownership_transfer_to_same_payer_skips_debt_notification(db_session):
    """Handing a bill back to its current payer changes nothing and says nothing."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    other = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor, "Debtor")
    await _make_member(db_session, tenant_id, other, "Other")

    service = CashOutService(db_session)
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Court booking",
        category="court",
        line_items_data=_three_line_items(paid_by, debtor, other),
    )
    await _approve_to_close(service, cash_out)

    await service.transfer_ownership(cash_out.id, paid_by, paid_by)

    stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.type == "debt_transfer_created",
    )
    assert list((await db_session.execute(stmt)).scalars().all()) == []


@pytest.mark.asyncio
async def test_cosmetic_edit_keeps_the_settlement_batch_payable(db_session):
    """A silent edit must still re-point the batch at the replacement debt.

    The edit form re-submits identical line items, so the sync withdraws the
    old transfers and creates new ones. If the batch kept pointing at the
    withdrawn rows, a payment against it would count as an overpayment (credit
    for the debtor) while the replacement debt stayed open.
    """
    from courtpay.models.settlement import SettlementBatch
    from courtpay.models.transfer import Transfer
    from courtpay.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor, "Debtor")

    service = CashOutService(db_session)
    line_items = [
        {
            "description": "Court",
            "quantity": 1,
            "unit_price": 90_000,
            "discount_amount": 0,
            "participant_ids": [paid_by, debtor],
        }
    ]
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Court booking",
        category="court",
        line_items_data=line_items,
    )
    await _approve_to_close(service, cash_out)

    # The debtor asks to settle: that is the one moment the payer is told.
    settlements = SettlementService(db_session)
    batch = await settlements.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor,
        to_member_id=paid_by,
        created_by=debtor,
    )
    notified = list(
        (
            await db_session.execute(
                select(Notification).where(
                    Notification.tenant_id == tenant_id,
                    Notification.type == "settlement_created",
                )
            )
        )
        .scalars()
        .all()
    )
    assert [(row.member_id, row.notif_metadata["batch_id"]) for row in notified] == [
        (paid_by, str(batch.id))
    ]

    # Cosmetic edit: title changes, splits are re-submitted unchanged.
    await service.update(
        cash_out.id,
        actor_member_id=paid_by,
        title="Court booking (fixed)",
        line_items_data=line_items,
    )

    # The re-sync is bookkeeping: the creditor hears nothing about it.
    notifications_after = list(
        (
            await db_session.execute(
                select(Notification).where(
                    Notification.tenant_id == tenant_id,
                    Notification.type == "settlement_created",
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(notifications_after) == 1

    live_debts = list(
        (
            await db_session.execute(
                select(Transfer).where(
                    Transfer.tenant_id == tenant_id,
                    Transfer.from_member_id == debtor,
                    Transfer.status.in_(("pending", "progressing", "partially_paid")),
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(live_debts) == 1

    # The batch now tracks the replacement debt, not the withdrawn rows.
    reconciled = await db_session.get(SettlementBatch, batch.id)
    await db_session.refresh(reconciled)
    assert reconciled.total_amount == 45_000
    assert reconciled.transfer_count == 1

    paid = await settlements.apply_payment(batch.id, 45_000, caps_to_outstanding=True)

    assert paid.paid_amount == 45_000
    assert paid.status == "paid"
    # No overpayment credit was minted for the debtor.
    credits = list(
        (
            await db_session.execute(
                select(Transfer).where(
                    Transfer.tenant_id == tenant_id,
                    Transfer.to_member_id == debtor,
                    Transfer.from_member_id.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    assert credits == []


@pytest.mark.asyncio
async def test_resend_closed_notifications_only_payer_or_creator(db_session):
    """A repeat send is allowed for the payer/creator, not another debtor."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor, "Debtor")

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
    await _approve_to_close(service, cash_out)

    stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.member_id == debtor,
        Notification.type == "cash_out_closed",
    )
    assert len((await db_session.execute(stmt)).scalars().all()) == 1

    await service.resend_closed_notifications(cash_out.id, paid_by)
    assert len((await db_session.execute(stmt)).scalars().all()) == 2

    with pytest.raises(ValueError, match="Access denied"):
        await service.resend_closed_notifications(cash_out.id, debtor)

    open_cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by,
        paid_by=paid_by,
        title="Open booking",
        category="court",
        line_items_data=[
            {
                "description": "Court 2",
                "quantity": 1,
                "unit_price": 50000,
                "discount_amount": 0,
                "participant_ids": [paid_by, debtor],
            }
        ],
    )
    with pytest.raises(ValueError, match="non-closed"):
        await service.resend_closed_notifications(open_cash_out.id, paid_by)


@pytest.mark.asyncio
async def test_resend_uses_remaining_amount_and_skips_paid_debtor(db_session):
    """A resend must not ask for money the debtor already paid."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    await _make_member(db_session, tenant_id, paid_by, "Payer")
    await _make_member(db_session, tenant_id, debtor, "Debtor")
    db_session.add(
        BankConfig(
            tenant_id=tenant_id,
            bank_bin="970436",
            bank_name="VCB",
            bank_short_name="VCB",
            bank_account_number="1234567890",
            bank_account_name="Test",
            is_default=True,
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
    await _approve_to_close(service, cash_out)

    transfer = (
        await db_session.execute(
            select(Transfer).where(
                Transfer.cash_out_id == cash_out.id,
                Transfer.from_member_id == debtor,
            )
        )
    ).scalar_one()
    transfer.paid_amount = 40000
    transfer.status = "partially_paid"
    await db_session.flush()

    stmt = (
        select(Notification)
        .where(
            Notification.tenant_id == tenant_id,
            Notification.member_id == debtor,
            Notification.type == "cash_out_closed",
        )
        .order_by(Notification.created_at)
    )
    await service.resend_closed_notifications(cash_out.id, paid_by)
    rows = (await db_session.execute(stmt)).scalars().all()
    assert len(rows) == 2
    resent = rows[-1]
    assert "10,000 VND" in resent.message
    assert resent.notif_metadata["share_amount"] == 10000
    match = re.search(
        r"5303704\d*54(\d{2})(\d{5})", resent.notif_metadata["qr_payload"]
    )
    assert match and int(match.group(2)) == 10000

    transfer.paid_amount = transfer.amount
    transfer.status = "completed"
    await db_session.flush()

    await service.resend_closed_notifications(cash_out.id, paid_by)
    rows = (await db_session.execute(stmt)).scalars().all()
    assert len(rows) == 2
