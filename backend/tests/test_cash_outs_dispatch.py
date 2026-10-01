"""Tests for CashOutService notification dispatch (queue injection + bill worker entry).

Covers:
- CashOutService accepts queue in __init__
- create() enqueues send_bill_notification_job with event='created'
- close() enqueues send_bill_notification_job with event='closed'
- queue=None preserves backward-compat behavior (no enqueue)
- dispatch_bill_notifications(event='created') sends 1 in-app row
- dispatch_bill_notifications(event='closed') sends N rows minus paid_by
- dispatch_bill_notifications warns when cash_out not found
"""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.cash_outs.service import CashOutService
from app.tasks.queue import TaskQueue


@pytest.fixture
def mock_queue():
    return AsyncMock(spec=TaskQueue)


def test_cash_out_service_accepts_queue_in_constructor(mock_queue):
    """CashOutService can be constructed with an injected queue."""
    session = MagicMock()
    service = CashOutService(session, queue=mock_queue)
    assert service.queue is mock_queue


def test_cash_out_service_queue_defaults_to_none():
    """Backward compat: queue=None when not provided."""
    service = CashOutService(MagicMock())
    assert service.queue is None


@pytest.mark.asyncio
async def test_create_enqueues_bill_notification_with_created_event(
    db_session, mock_queue
):
    """create() enqueues send_bill_notification_job with event='created'."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    _make_member(db_session, tenant_id, paid_by, "Payer")

    service = CashOutService(db_session, queue=mock_queue)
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

    mock_queue.enqueue.assert_called_once()
    args = mock_queue.enqueue.call_args[0]
    assert args[0] == "send_bill_notification_job"
    assert args[1] == str(tenant_id)
    assert args[3] == "created"


@pytest.mark.asyncio
async def test_close_enqueues_bill_notification_with_closed_event(
    db_session, mock_queue
):
    """close() enqueues send_bill_notification_job with event='closed'."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    _make_member(db_session, tenant_id, paid_by, "Payer")
    _make_member(db_session, tenant_id, debtor, "Debtor")

    service = CashOutService(db_session, queue=mock_queue)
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
    mock_queue.enqueue.reset_mock()

    await service.close(cash_out.id)

    mock_queue.enqueue.assert_called_once()
    args = mock_queue.enqueue.call_args[0]
    assert args[0] == "send_bill_notification_job"
    assert args[1] == str(tenant_id)
    assert args[3] == "closed"


@pytest.mark.asyncio
async def test_create_without_queue_does_not_enqueue(db_session):
    """Backward compat: queue=None skips enqueue silently."""
    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    _make_member(db_session, tenant_id, paid_by, "Payer")

    service = CashOutService(db_session)  # no queue
    # Should not raise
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


@pytest.mark.asyncio
async def test_dispatch_bill_notifications_created_sends_one_in_app(db_session):
    """dispatch_bill_notifications('created') fires 1 in-app row to paid_by."""
    from app.models.notification import Notification

    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    _make_member(db_session, tenant_id, paid_by, "Payer")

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
                "participant_ids": [paid_by],
            }
        ],
    )
    # Wipe any notifications emitted during create (the worker path is exercised here)
    await db_session.commit()

    # Manually invoke dispatch
    await service.dispatch_bill_notifications(
        tenant_id=tenant_id,
        cash_out_id=cash_out.id,
        event="created",
    )
    await db_session.commit()

    from sqlalchemy import select

    stmt = select(Notification).where(Notification.member_id == paid_by)
    notifs = list((await db_session.execute(stmt)).scalars().all())
    assert len(notifs) == 1
    assert notifs[0].type == "cash_out_created"


@pytest.mark.asyncio
async def test_dispatch_bill_notifications_closed_sends_to_debtors_only(
    db_session,
):
    """dispatch_bill_notifications('closed') fires N rows minus paid_by."""
    from app.models.notification import Notification
    from sqlalchemy import select

    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor1 = uuid.uuid4()
    debtor2 = uuid.uuid4()
    _make_member(db_session, tenant_id, paid_by, "Payer")
    _make_member(db_session, tenant_id, debtor1, "Debtor1")
    _make_member(db_session, tenant_id, debtor2, "Debtor2")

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
                "unit_price": 90000,
                "discount_amount": 0,
                "participant_ids": [paid_by, debtor1, debtor2],
            }
        ],
    )
    await service.close(cash_out.id)
    await db_session.commit()

    # Now manually invoke dispatch as the worker would
    await service.dispatch_bill_notifications(
        tenant_id=tenant_id,
        cash_out_id=cash_out.id,
        event="closed",
    )
    await db_session.commit()

    stmt = select(Notification).where(Notification.type == "cash_out_closed")
    notifs = list((await db_session.execute(stmt)).scalars().all())
    member_ids = {n.member_id for n in notifs}
    assert debtor1 in member_ids
    assert debtor2 in member_ids
    assert paid_by not in member_ids


@pytest.mark.asyncio
async def test_dispatch_bill_notifications_warns_when_missing(db_session, caplog):
    """Missing cash_out → warn + return; no notifications created."""
    from app.models.notification import Notification
    from sqlalchemy import select
    import logging

    service = CashOutService(db_session)
    with caplog.at_level(logging.WARNING):
        await service.dispatch_bill_notifications(
            tenant_id=uuid.uuid4(),
            cash_out_id=uuid.uuid4(),
            event="created",
        )
    assert any("not found" in r.message for r in caplog.records)

    stmt = select(Notification)
    notifs = list((await db_session.execute(stmt)).scalars().all())
    assert notifs == []


@pytest.mark.asyncio
async def test_dispatch_bill_notifications_closed_includes_share_qr(db_session):
    """Closed dispatch: each debtor's notification includes share QR + bank details.

    QR content matches the sepay webhook pattern BM{transfer.id.hex.upper()}.
    """
    from app.models.bank_config import BankConfig
    from app.models.notification import Notification
    from app.models.transfer import Transfer
    from sqlalchemy import select

    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    _make_member(db_session, tenant_id, paid_by, "Payer")
    _make_member(db_session, tenant_id, debtor, "Debtor")

    # Tenant default bank config used by the QR builder
    bank = BankConfig(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        bank_bin="970436",
        bank_name="Vietcombank",
        bank_short_name="VCB",
        bank_account_number="1234567890",
        bank_account_name="PAYER NAME",
        is_default=True,
    )
    db_session.add(bank)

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
                "unit_price": 90000,
                "discount_amount": 0,
                "participant_ids": [paid_by, debtor],
            }
        ],
    )
    await service.close(cash_out.id)
    await db_session.commit()

    await service.dispatch_bill_notifications(
        tenant_id=tenant_id,
        cash_out_id=cash_out.id,
        event="closed",
    )
    await db_session.commit()

    stmt = select(Notification).where(Notification.member_id == debtor)
    notifs = list((await db_session.execute(stmt)).scalars().all())
    assert len(notifs) == 1
    meta = notifs[0].notif_metadata
    assert meta["share_amount"] == 45000
    assert meta["cash_out_id"] == str(cash_out.id)
    assert meta["qr_payload"], "qr_payload should be present in notif_metadata"
    assert meta["bank_details"]["bank_bin"] == "970436"
    assert meta["bank_details"]["bank_account_number"] == "1234567890"
    assert meta["bank_details"]["bank_account_name"] == "PAYER NAME"

    # Verify QR content matches the sepay-matches transfer id
    transfer_stmt = select(Transfer).where(
        Transfer.cash_out_id == cash_out.id, Transfer.from_member_id == debtor
    )
    transfer = (await db_session.execute(transfer_stmt)).scalar_one()
    expected_content = f"BM{transfer.id.hex.upper()}"
    assert expected_content in meta["qr_payload"]


@pytest.mark.asyncio
async def test_dispatch_bill_notifications_closed_without_bank_config(db_session):
    """Closed dispatch without tenant bank config: notification still fires, qr absent."""
    from app.models.notification import Notification
    from sqlalchemy import select

    tenant_id = uuid.uuid4()
    paid_by = uuid.uuid4()
    debtor = uuid.uuid4()
    _make_member(db_session, tenant_id, paid_by, "Payer")
    _make_member(db_session, tenant_id, debtor, "Debtor")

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
                "unit_price": 90000,
                "discount_amount": 0,
                "participant_ids": [paid_by, debtor],
            }
        ],
    )
    await service.close(cash_out.id)
    await db_session.commit()

    await service.dispatch_bill_notifications(
        tenant_id=tenant_id,
        cash_out_id=cash_out.id,
        event="closed",
    )
    await db_session.commit()

    stmt = select(Notification).where(Notification.member_id == debtor)
    notifs = list((await db_session.execute(stmt)).scalars().all())
    assert len(notifs) == 1
    meta = notifs[0].notif_metadata
    assert meta["share_amount"] == 45000
    assert meta.get("qr_payload") is None
    assert meta.get("bank_details") is None


def _make_member(db_session, tenant_id, member_id, name):
    """Insert a minimal TenantMember for tests."""
    from app.models.tenant_member import TenantMember

    m = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=None,
        name=name,
        balance=0,
    )
    db_session.add(m)
    return m
