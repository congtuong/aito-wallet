"""Tests for net settlement functionality — TDD RED→GREEN→REFACTOR.

Covers:
- create_net_settlement: completes originals, creates synthetic transfer+batch
- apply_payment on synthetic batch: works via normal FIFO (no custom logic)
- bulk_create_net_settlements: all pairs and self-scope filtering
"""

import uuid
from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.settlement import SettlementBatch, settlement_batch_transfers
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.debt_calculation.service import DebtCalculationService
from courtpay.services.settlements.service import SettlementService
from courtpay.services.transfers.port import new_transfer_service


# --- Helpers ---


async def _create_member(
    db: AsyncSession, tenant_id: uuid.UUID, name: str
) -> TenantMember:
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name=name,
        role="member",
        balance=0,
        joined_at=datetime.now(),
    )
    db.add(member)
    await db.flush()
    return member


async def _create_pending_transfer(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    amount: int,
) -> Transfer:
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        amount=amount,
        description="test transfer",
        created_by=from_member_id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db.add(transfer)
    await db.flush()
    return transfer


# --- create_net_settlement tests ---


@pytest.mark.asyncio
async def test_create_net_settlement_completes_originals(db_session):
    """Original transfers completed, synthetic created with net amount."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    t1 = await _create_pending_transfer(db_session, tenant_id, member_a.id, member_b.id, 50_000)
    t2 = await _create_pending_transfer(db_session, tenant_id, member_b.id, member_a.id, 30_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.create_net_settlement(
        tenant_id=tenant_id,
        from_member_id=member_a.id,
        to_member_id=member_b.id,
        net_amount=20_000,
        created_by=member_a.id,
    )

    # Batch assertions
    assert batch.status == "pending"
    assert batch.total_amount == 20_000
    assert batch.transfer_count == 1
    assert batch.from_member_id == member_a.id
    assert batch.to_member_id == member_b.id

    # Original transfers completed
    await db_session.refresh(t1)
    await db_session.refresh(t2)
    assert t1.status == "completed"
    assert t1.completed_at is not None
    assert "net settlement" in t1.description
    assert t2.status == "completed"
    assert t2.completed_at is not None
    assert "net settlement" in t2.description

    # Synthetic transfer exists
    assert len(batch.transfers) == 1
    synthetic = batch.transfers[0]
    assert synthetic.source == "net_settlement"
    assert synthetic.amount == 20_000
    assert synthetic.from_member_id == member_a.id
    assert synthetic.to_member_id == member_b.id
    assert synthetic.status == "pending"


@pytest.mark.asyncio
async def test_create_net_settlement_normal_fifo(db_session):
    """Synthetic transfer completes via normal apply_payment (no custom logic)."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    await _create_pending_transfer(db_session, tenant_id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant_id, member_b.id, member_a.id, 30_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.create_net_settlement(
        tenant_id=tenant_id,
        from_member_id=member_a.id,
        to_member_id=member_b.id,
        net_amount=20_000,
        created_by=member_a.id,
    )

    # Pay full net amount via normal apply_payment
    updated = await service.apply_payment(batch.id, 20_000)

    assert updated.status == "paid"
    assert updated.paid_amount == 20_000

    # Synthetic transfer should be completed (query directly; batch.transfers empty after unlink)
    stmt = select(Transfer).where(Transfer.source == "net_settlement")
    result = await db_session.execute(stmt)
    synthetic = result.scalar_one()
    assert synthetic.status == "completed"
    assert synthetic.completed_at is not None


@pytest.mark.asyncio
async def test_create_net_settlement_rejects_non_positive_amount(db_session):
    """Should raise ValueError when net_amount <= 0."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    service = SettlementService(db_session)
    with pytest.raises(ValueError, match="Net amount must be positive"):
        await service.create_net_settlement(
            tenant_id=tenant_id,
            from_member_id=member_a.id,
            to_member_id=member_b.id,
            net_amount=0,
            created_by=member_a.id,
        )


# --- bulk_create_net_settlements tests ---


@pytest.mark.asyncio
async def test_bulk_create_net_settlements(db_session):
    """Should create batches for all pairwise net debts."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")
    member_c = await _create_member(db_session, tenant_id, "Charlie")

    # A->B 50k, B->A 30k, B->C 20k
    await _create_pending_transfer(db_session, tenant_id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant_id, member_b.id, member_a.id, 30_000)
    await _create_pending_transfer(db_session, tenant_id, member_b.id, member_c.id, 20_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batches = await service.bulk_create_net_settlements(
        tenant_id=tenant_id,
        member_id=None,
        created_by=member_a.id,
    )

    assert len(batches) == 2
    amounts = {(b.from_member_id, b.to_member_id): b.total_amount for b in batches}
    assert amounts[(member_a.id, member_b.id)] == 20_000
    assert amounts[(member_b.id, member_c.id)] == 20_000


@pytest.mark.asyncio
async def test_bulk_create_self_scope(db_session):
    """Self scope: only create batches where member_id is the debtor."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")
    member_c = await _create_member(db_session, tenant_id, "Charlie")

    # A->B 50k, B->A 30k, B->C 20k
    await _create_pending_transfer(db_session, tenant_id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant_id, member_b.id, member_a.id, 30_000)
    await _create_pending_transfer(db_session, tenant_id, member_b.id, member_c.id, 20_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batches = await service.bulk_create_net_settlements(
        tenant_id=tenant_id,
        member_id=member_a.id,  # self scope
        created_by=member_a.id,
    )

    # Only A->B 20k should be created
    assert len(batches) == 1
    assert batches[0].from_member_id == member_a.id
    assert batches[0].to_member_id == member_b.id
    assert batches[0].total_amount == 20_000


@pytest.mark.asyncio
async def test_bulk_create_empty_when_no_debts(db_session):
    """Should return empty list when there are no pending debts."""
    tenant_id = uuid.uuid4()
    await _create_member(db_session, tenant_id, "Alice")

    service = SettlementService(db_session)
    batches = await service.bulk_create_net_settlements(
        tenant_id=tenant_id,
        member_id=None,
        created_by=uuid.uuid4(),
    )

    assert batches == []


@pytest.mark.asyncio
async def test_create_net_settlement_is_idempotent(db_session):
    """Opening the same net request twice reuses one batch and one synthetic."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    a_to_b = await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 60_000
    )
    b_to_a = await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_a.id, 20_000
    )
    await db_session.commit()

    service = SettlementService(db_session)
    first = await service.create_net_settlement(
        tenant_id=tenant_id,
        from_member_id=member_a.id,
        to_member_id=member_b.id,
        net_amount=40_000,
        created_by=member_a.id,
    )
    second = await service.create_net_settlement(
        tenant_id=tenant_id,
        from_member_id=member_a.id,
        to_member_id=member_b.id,
        net_amount=40_000,
        created_by=member_a.id,
    )

    assert second.id == first.id
    synthetic = (
        await db_session.execute(
            select(Transfer).where(Transfer.source == "net_settlement")
        )
    ).scalars().all()
    assert len(synthetic) == 1
    assert synthetic[0].from_member_id == member_a.id
    assert synthetic[0].to_member_id == member_b.id
    assert synthetic[0].amount == 40_000
    await db_session.refresh(a_to_b)
    await db_session.refresh(b_to_a)
    assert a_to_b.status == b_to_a.status == "completed"
    assert a_to_b.paid_amount == 60_000
    assert b_to_a.paid_amount == 20_000


@pytest.mark.asyncio
async def test_create_net_settlement_rejects_payment_after_snapshot(db_session):
    """A payment between the route's snapshot and the pair lock is not erased."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    a_to_b = await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 60_000
    )
    b_to_a = await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_a.id, 20_000
    )
    await db_session.commit()

    service = SettlementService(db_session)
    snapshot = await DebtCalculationService(db_session).get_pairwise_net_debts(
        tenant_id
    )
    pair = next(d for d in snapshot if d.from_member_id == member_a.id)
    assert pair.net_amount == 40_000

    # The debtor pays the full A->B debt after the snapshot was taken.
    a_to_b.paid_amount = a_to_b.amount
    a_to_b.status = "completed"
    await db_session.flush()

    with pytest.raises(ValueError, match="direction changed"):
        await service.create_net_settlement(
            tenant_id=tenant_id,
            from_member_id=member_a.id,
            to_member_id=member_b.id,
            net_amount=pair.net_amount,
            created_by=member_a.id,
        )

    batches = (
        await db_session.execute(
            select(SettlementBatch).where(SettlementBatch.tenant_id == tenant_id)
        )
    ).scalars().all()
    assert batches == []
    await db_session.refresh(b_to_a)
    assert b_to_a.status == "pending"


@pytest.mark.asyncio
async def test_net_settlement_cancels_opposite_pending_batch(db_session):
    """The B->A batch left by notification cannot be paid after A->B nets it."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    transfer_service = new_transfer_service(db_session)
    for _ in range(2):
        await transfer_service.create(
            tenant_id=tenant_id,
            cash_out_id=None,
            from_id=member_a.id,
            to_id=member_b.id,
            amount=30_000,
            status="pending",
            notify_debtor=False,
        )
    await transfer_service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=member_b.id,
        to_id=member_a.id,
        amount=20_000,
        status="pending",
        notify_debtor=True,
    )
    await db_session.commit()

    service = SettlementService(db_session)
    stale = (
        await db_session.execute(
            select(SettlementBatch).where(
                SettlementBatch.tenant_id == tenant_id,
                SettlementBatch.from_member_id == member_b.id,
                SettlementBatch.to_member_id == member_a.id,
                SettlementBatch.status == "pending",
            )
        )
    ).scalar_one()
    assert stale.total_amount == 20_000

    batch = await service.create_net_settlement(
        tenant_id=tenant_id,
        from_member_id=member_a.id,
        to_member_id=member_b.id,
        net_amount=40_000,
        created_by=member_a.id,
    )
    await db_session.refresh(stale)
    assert stale.status == "cancelled"
    assert batch.status == "pending"
    assert batch.total_amount == 40_000

    with pytest.raises(ValueError, match="Cannot apply payment"):
        await service.apply_payment(stale.id, 20_000)
