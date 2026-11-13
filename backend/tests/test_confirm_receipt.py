"""confirm_receipt: one engine, two scopes, one authority rule.

The transfer scope must only ever pay the transfer the notification names; the
batch scope pays oldest-first. A topup has no sender, so its ``to_member_id``
is the depositor — they may not confirm their own money.
"""

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from courtpay.models.settlement import SettlementBatch
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.settlements.service import SettlementService
from courtpay.services.transfers.authorization import PermissionDenied


async def _member(db, tenant_id, name, role="member"):
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name=name,
        role=role,
        balance=0,
        joined_at=datetime.now(),
    )
    db.add(member)
    await db.flush()
    return member


async def _transfer(db, tenant_id, from_id, to_id, amount, *, status, created_at):
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=from_id,
        to_member_id=to_id,
        amount=amount,
        description="debt",
        created_by=from_id,
        status=status,
        settlement_method="manual",
        source="manual",
        created_at=created_at,
    )
    db.add(transfer)
    await db.flush()
    return transfer


def _ts(minutes: int) -> datetime:
    return datetime.now() - timedelta(minutes=minutes)


@pytest.mark.asyncio
async def test_transfer_scope_pays_only_that_transfer(db_session):
    """Approving the newer transfer must not settle the older one through FIFO."""
    tenant_id = uuid.uuid4()
    creditor = await _member(db_session, tenant_id, "Creditor")
    debtor = await _member(db_session, tenant_id, "Debtor")

    older = await _transfer(
        db_session, tenant_id, debtor.id, creditor.id, 100_000,
        status="pending", created_at=_ts(30),
    )
    newer = await _transfer(
        db_session, tenant_id, debtor.id, creditor.id, 30_000,
        status="progressing", created_at=_ts(1),
    )
    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )
    assert batch.total_amount == 130_000
    await db_session.commit()

    paid = await service.confirm_receipt(creditor, transfer_id=newer.id)

    assert paid.id == newer.id
    await db_session.refresh(older)
    await db_session.refresh(newer)
    assert newer.status == "completed"
    assert older.status == "pending"

    refreshed = await db_session.get(SettlementBatch, batch.id)
    await db_session.refresh(refreshed)
    assert refreshed.total_amount == 100_000

    credits = list(
        (
            await db_session.execute(
                select(Transfer).where(
                    Transfer.tenant_id == tenant_id,
                    Transfer.from_member_id.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    assert credits == []


@pytest.mark.asyncio
async def test_transfer_scope_refuses_more_than_the_remaining_amount(db_session):
    tenant_id = uuid.uuid4()
    creditor = await _member(db_session, tenant_id, "Creditor")
    debtor = await _member(db_session, tenant_id, "Debtor")
    transfer = await _transfer(
        db_session, tenant_id, debtor.id, creditor.id, 30_000,
        status="progressing", created_at=_ts(1),
    )
    await db_session.commit()

    with pytest.raises(ValueError, match="remaining"):
        await SettlementService(db_session).confirm_receipt(
            creditor, transfer_id=transfer.id, amount=40_000
        )


@pytest.mark.asyncio
async def test_topup_can_only_be_confirmed_by_staff(db_session):
    """The depositor of a topup must not confirm their own money."""
    tenant_id = uuid.uuid4()
    depositor = await _member(db_session, tenant_id, "Depositor")
    admin = await _member(db_session, tenant_id, "Admin", role="admin")
    topup = await _transfer(
        db_session, tenant_id, None, depositor.id, 200_000,
        status="progressing", created_at=_ts(1),
    )
    await db_session.commit()

    service = SettlementService(db_session)
    with pytest.raises(PermissionDenied):
        await service.confirm_receipt(depositor, transfer_id=topup.id)

    paid = await service.confirm_receipt(admin, transfer_id=topup.id)
    assert paid.status == "completed"


@pytest.mark.asyncio
async def test_batch_scope_pays_fifo_and_refuses_overpayment(db_session):
    tenant_id = uuid.uuid4()
    creditor = await _member(db_session, tenant_id, "Creditor")
    debtor = await _member(db_session, tenant_id, "Debtor")
    await _transfer(
        db_session, tenant_id, debtor.id, creditor.id, 100_000,
        status="pending", created_at=_ts(30),
    )
    await _transfer(
        db_session, tenant_id, debtor.id, creditor.id, 30_000,
        status="pending", created_at=_ts(1),
    )
    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )
    await db_session.commit()

    with pytest.raises(ValueError, match="outstanding"):
        await service.confirm_receipt(creditor, batch_id=batch.id, amount=140_000)

    paid = await service.confirm_receipt(creditor, batch_id=batch.id, amount=130_000)
    assert paid.status == "paid"
    assert paid.paid_amount == 130_000


@pytest.mark.asyncio
async def test_batch_scope_rejects_a_debtor(db_session):
    tenant_id = uuid.uuid4()
    creditor = await _member(db_session, tenant_id, "Creditor")
    debtor = await _member(db_session, tenant_id, "Debtor")
    await _transfer(
        db_session, tenant_id, debtor.id, creditor.id, 50_000,
        status="pending", created_at=_ts(5),
    )
    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )
    await db_session.commit()

    with pytest.raises(PermissionDenied):
        await service.confirm_receipt(debtor, batch_id=batch.id)
