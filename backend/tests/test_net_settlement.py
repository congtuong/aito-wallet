"""Tests for net settlement functionality — TDD RED→GREEN→REFACTOR.

Covers:
- create_net_settlement: offsets the smaller side FIFO against the larger
- apply_payment on the remaining net batch: works through the normal FIFO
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
async def test_create_net_settlement_offsets_the_smaller_side_fifo(db_session):
    """The opposite side is consumed; the larger side keeps its remaining rows."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    t1 = await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 50_000
    )
    t2 = await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_a.id, 30_000
    )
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

    # The 30k opposite transfer is consumed by the offset.
    await db_session.refresh(t1)
    await db_session.refresh(t2)
    assert t1.status == "partially_paid"
    assert t1.paid_amount == 30_000
    assert t1.remaining_amount == 20_000
    assert t2.status == "completed"
    assert t2.paid_amount == 30_000
    assert t2.completed_at is not None
    assert "offset by net settlement" in t2.description

    # The remaining 20k is the original A->B row, not a synthetic transfer.
    assert len(batch.transfers) == 1
    assert batch.transfers[0].id == t1.id
    assert batch.transfers[0].source != "net_settlement"
    assert (
        await db_session.execute(
            select(Transfer).where(Transfer.source == "net_settlement")
        )
    ).scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_create_net_settlement_normal_fifo(db_session):
    """The remaining original transfer completes via normal apply_payment."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 50_000
    )
    await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_a.id, 30_000
    )
    await db_session.commit()

    service = SettlementService(db_session)
    t1 = (
        await db_session.execute(
            select(Transfer).where(
                Transfer.tenant_id == tenant_id,
                Transfer.from_member_id == member_a.id,
            )
        )
    ).scalar_one()
    batch = await service.create_net_settlement(
        tenant_id=tenant_id,
        from_member_id=member_a.id,
        to_member_id=member_b.id,
        net_amount=20_000,
        created_by=member_a.id,
    )

    # Pay full net amount via normal apply_payment.
    updated = await service.apply_payment(batch.id, 20_000)

    assert updated.status == "paid"
    assert updated.paid_amount == 20_000
    await db_session.refresh(t1)
    assert t1.status == "completed"
    assert t1.completed_at is not None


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
    await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 50_000
    )
    await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_a.id, 30_000
    )
    await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_c.id, 20_000
    )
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
    await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 50_000
    )
    await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_a.id, 30_000
    )
    await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_c.id, 20_000
    )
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
    """Opening the same net request twice reuses one remaining-debt batch."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    a_to_b_first = await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 30_000
    )
    a_to_b_second = await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 30_000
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
    await db_session.refresh(a_to_b_first)
    await db_session.refresh(a_to_b_second)
    await db_session.refresh(b_to_a)

    assert b_to_a.status == "completed"
    assert b_to_a.paid_amount == 20_000
    assert {a_to_b_first.status, a_to_b_second.status} == {
        "partially_paid",
        "pending",
    }
    partial = a_to_b_first if a_to_b_first.status == "partially_paid" else a_to_b_second
    pending = a_to_b_second if partial is a_to_b_first else a_to_b_first
    assert partial.paid_amount == 20_000
    assert partial.remaining_amount == 10_000
    assert pending.paid_amount == 0
    assert pending.remaining_amount == 30_000
    assert first.transfer_count == 2
    assert first.total_amount == 40_000
    assert (
        await db_session.execute(
            select(Transfer).where(Transfer.source == "net_settlement")
        )
    ).scalar_one_or_none() is None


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
        (
            await db_session.execute(
                select(SettlementBatch).where(SettlementBatch.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    assert batches == []
    await db_session.refresh(b_to_a)
    assert b_to_a.status == "pending"


@pytest.mark.asyncio
async def test_net_settlement_cancels_opposite_pending_batch(db_session):
    """The B->A batch left by notification cannot be paid after A->B nets it."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 30_000
    )
    await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 30_000
    )
    await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_a.id, 20_000
    )
    await db_session.commit()

    service = SettlementService(db_session)
    stale = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=member_b.id,
        to_member_id=member_a.id,
        created_by=member_b.id,
    )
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
    assert batch.transfer_count == 2
    transfers = (
        (
            await db_session.execute(
                select(Transfer).where(Transfer.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    statuses = {t.status for t in transfers}
    assert statuses == {"completed", "partially_paid", "pending"}
    assert sum(t.remaining_amount for t in transfers) == 40_000

    with pytest.raises(ValueError, match="Cannot apply payment"):
        await service.apply_payment(stale.id, 20_000)


@pytest.mark.asyncio
async def test_creating_opposite_transfer_nets_immediately(db_session):
    """No explicit settlement call: the third transfer triggers the offset."""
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
    )

    transfers = (
        (
            await db_session.execute(
                select(Transfer).where(Transfer.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    assert {t.status for t in transfers} == {
        "completed",
        "partially_paid",
        "pending",
    }
    assert sum(t.remaining_amount for t in transfers) == 40_000

    batch = (
        await db_session.execute(
            select(SettlementBatch).where(
                SettlementBatch.tenant_id == tenant_id,
                SettlementBatch.status == "pending",
            )
        )
    ).scalar_one()
    assert batch.from_member_id == member_a.id
    assert batch.to_member_id == member_b.id
    assert batch.total_amount == 40_000
    assert batch.transfer_count == 2


@pytest.mark.asyncio
async def test_second_offset_can_reuse_an_offset_funded_partial_batch(db_session):
    """A fourth B->A 5k offsets again; no cash was paid on the first batch."""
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
    )
    first_batch = (
        await db_session.execute(
            select(SettlementBatch).where(
                SettlementBatch.tenant_id == tenant_id,
                SettlementBatch.status == "pending",
            )
        )
    ).scalar_one()
    assert first_batch.total_amount == 40_000

    await transfer_service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=member_b.id,
        to_id=member_a.id,
        amount=5_000,
        status="pending",
    )

    transfers = (
        (
            await db_session.execute(
                select(Transfer).where(Transfer.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    a_to_b = [t for t in transfers if t.from_member_id == member_a.id]
    b_to_a = [t for t in transfers if t.from_member_id == member_b.id]
    assert sorted(t.amount for t in b_to_a) == [5_000, 20_000]
    assert all(t.status == "completed" for t in b_to_a)
    assert all(t.paid_amount == t.amount for t in b_to_a)

    partial = next(t for t in a_to_b if t.status == "partially_paid")
    pending = next(t for t in a_to_b if t.status == "pending")
    assert partial.amount == 30_000
    assert partial.paid_amount == 25_000
    assert partial.remaining_amount == 5_000
    assert pending.amount == 30_000
    assert pending.paid_amount == 0
    assert sum(t.remaining_amount for t in transfers) == 35_000

    batches = (
        (
            await db_session.execute(
                select(SettlementBatch).where(
                    SettlementBatch.tenant_id == tenant_id,
                    SettlementBatch.status == "pending",
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(batches) == 1
    assert batches[0].total_amount == 35_000
    assert batches[0].transfer_count == 2
    assert batches[0].paid_amount == 0


@pytest.mark.asyncio
async def test_auto_net_rejection_leaves_both_batches_unchanged(db_session):
    """A reverse batch with cash aborts the attempt before target cancellation."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 60_000
    )
    reverse_transfer = await _create_pending_transfer(
        db_session, tenant_id, member_b.id, member_a.id, 20_000
    )
    await db_session.commit()

    service = SettlementService(db_session)
    target_batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=member_a.id,
        to_member_id=member_b.id,
        created_by=member_a.id,
    )
    reverse_batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=member_b.id,
        to_member_id=member_a.id,
        created_by=member_b.id,
    )
    reverse_batch.paid_amount = 10_000
    reverse_transfer.paid_amount = 10_000
    reverse_transfer.status = "partially_paid"
    await db_session.flush()

    result = await service.auto_net_pair(
        tenant_id=tenant_id,
        from_member_id=member_a.id,
        to_member_id=member_b.id,
        created_by=member_a.id,
    )
    assert result is None

    await db_session.refresh(target_batch)
    await db_session.refresh(reverse_batch)
    assert target_batch.status == "pending"
    assert reverse_batch.status == "pending"
    assert reverse_batch.paid_amount == 10_000
