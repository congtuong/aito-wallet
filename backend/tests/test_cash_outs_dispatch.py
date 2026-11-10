"""Tests for CashOutService notification dispatch (outbox path).

Phase 04 rewrite: notifications are written via NotificationOutbox.enqueue
inside the same TX as create/close — no queue, no worker hop.
"""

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
from sqlalchemy import select

from courtpay.models.bank_config import BankConfig
from courtpay.models.notification import Notification
from courtpay.services.cash_outs.service import CashOutService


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
