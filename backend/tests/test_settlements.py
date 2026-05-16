"""Tests for settlement service - TDD RED phase.

Tests cover:
- get_debt_pairs: aggregate debts grouped by creditor
- get_or_create_batch: idempotent batch creation
- complete_batch: webhook/manual completion
- cancel_batch: cancel pending batch
- Edge cases: no debts, amount mismatch, already-settled transfers
"""

import uuid
from datetime import datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.settlement import SettlementBatch, settlement_batch_transfers
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer


# --- Helpers ---


async def _create_member(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    name: str,
    *,
    role: str = "member",
) -> TenantMember:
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


async def _create_pending_transfer(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    amount: int,
    *,
    status: str = "pending",
) -> Transfer:
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        amount=amount,
        description="test transfer",
        created_by=from_member_id,
        status=status,
        settlement_method="manual",
        source="manual",
    )
    db.add(transfer)
    await db.flush()
    return transfer


# --- Tests ---


@pytest.mark.asyncio
async def test_get_debt_pairs_returns_aggregated_debts(db_session):
    """Should return debts grouped by creditor with total amount and count."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 30_000)
    await db_session.commit()

    service = SettlementService(db_session)
    pairs = await service.get_debt_pairs(tenant_id, debtor.id)

    assert len(pairs) == 1
    assert pairs[0]["to_member_id"] == creditor.id
    assert pairs[0]["to_member_name"] == "Creditor"
    assert pairs[0]["total_amount"] == 80_000
    assert pairs[0]["transfer_count"] == 2


@pytest.mark.asyncio
async def test_get_debt_pairs_returns_multiple_creditors(db_session):
    """Should return separate pairs for each creditor."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor_a = await _create_member(db_session, tenant_id, "CreditorA")
    creditor_b = await _create_member(db_session, tenant_id, "CreditorB")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor_a.id, 50_000)
    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor_b.id, 30_000)
    await db_session.commit()

    service = SettlementService(db_session)
    pairs = await service.get_debt_pairs(tenant_id, debtor.id)

    assert len(pairs) == 2
    amounts = {p["total_amount"] for p in pairs}
    assert amounts == {50_000, 30_000}


@pytest.mark.asyncio
async def test_get_debt_pairs_empty_when_no_debts(db_session):
    """Should return empty list when member has no pending debts."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    member = await _create_member(db_session, tenant_id, "Solo")
    await db_session.commit()

    service = SettlementService(db_session)
    pairs = await service.get_debt_pairs(tenant_id, member.id)

    assert pairs == []


@pytest.mark.asyncio
async def test_get_debt_pairs_ignores_completed_transfers(db_session):
    """Should only include pending and progressing transfers."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000, status="pending")
    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 30_000, status="progressing")
    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 20_000, status="completed")
    await db_session.commit()

    service = SettlementService(db_session)
    pairs = await service.get_debt_pairs(tenant_id, debtor.id)

    assert len(pairs) == 1
    assert pairs[0]["total_amount"] == 80_000  # 50k + 30k, not 20k
    assert pairs[0]["transfer_count"] == 2


@pytest.mark.asyncio
async def test_get_debt_pairs_ignores_topup_transfers(db_session):
    """Should only include transfers with a from_member_id (not topups)."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    member = await _create_member(db_session, tenant_id, "Member")

    # Topup transfer (from_member_id = None) should be excluded
    topup = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=None,
        to_member_id=member.id,
        amount=100_000,
        description="topup",
        created_by=member.id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db_session.add(topup)
    await db_session.commit()

    service = SettlementService(db_session)
    pairs = await service.get_debt_pairs(tenant_id, member.id)

    # Should not show as debtor for topups
    assert pairs == []


@pytest.mark.asyncio
async def test_get_or_create_batch_creates_new_batch(db_session):
    """Should create a new batch when none exists."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    t1 = await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    t2 = await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 30_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    assert batch.status == "pending"
    assert batch.total_amount == 80_000
    assert batch.transfer_count == 2
    assert batch.from_member_id == debtor.id
    assert batch.to_member_id == creditor.id
    assert len(batch.transfers) == 2


@pytest.mark.asyncio
async def test_get_or_create_batch_reuses_when_debts_unchanged(db_session):
    """Should return existing batch when debts haven't changed."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch1 = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )
    batch2 = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    assert batch1.id == batch2.id
    assert batch2.total_amount == 50_000


@pytest.mark.asyncio
async def test_get_or_create_batch_replaces_when_debts_changed(db_session):
    """Should cancel old batch and create new when debts changed."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch1 = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    # Add a new debt
    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 30_000)
    await db_session.commit()

    batch2 = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    # New batch created, old one cancelled
    assert batch2.id != batch1.id
    assert batch2.total_amount == 80_000
    assert batch2.transfer_count == 2

    # Refresh old batch to check it was cancelled
    await db_session.refresh(batch1)
    assert batch1.status == "cancelled"


@pytest.mark.asyncio
async def test_get_or_create_batch_raises_when_no_debts(db_session):
    """Should raise ValueError when no pending debts exist for the pair."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")
    await db_session.commit()

    service = SettlementService(db_session)

    with pytest.raises(ValueError, match="No pending debts"):
        await service.get_or_create_batch(
            tenant_id=tenant_id,
            from_member_id=debtor.id,
            to_member_id=creditor.id,
            created_by=debtor.id,
        )


@pytest.mark.asyncio
async def test_complete_batch_marks_all_transfers_completed(db_session):
    """Should complete all linked transfers and update balances."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor", role="member")
    creditor = await _create_member(db_session, tenant_id, "Creditor", role="admin")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 30_000)
    await db_session.commit()

    # Recalculate balances to reflect pending transfers
    from app.services.members.balance import recalculate
    await recalculate(db_session, debtor.id)
    await recalculate(db_session, creditor.id)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    completed = await service.complete_batch(
        batch_id=batch.id,
        paid_amount=80_000,
    )

    assert completed.status == "paid"
    assert completed.paid_at is not None

    # Check all transfers are completed
    for t in completed.transfers:
        assert t.status == "completed"
        assert t.completed_at is not None

    # Check balances updated - both 0 after settlement (debts cleared)
    await db_session.refresh(debtor)
    await db_session.refresh(creditor)
    assert debtor.balance == 0  # No more pending debts
    assert creditor.balance == 0  # Debts settled (money received via bank)


@pytest.mark.asyncio
async def test_complete_batch_rejects_amount_mismatch(db_session):
    """Should raise ValueError when paid amount doesn't match batch total."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    with pytest.raises(ValueError, match="Amount mismatch"):
        await service.complete_batch(
            batch_id=batch.id,
            paid_amount=40_000,  # Wrong amount
        )


@pytest.mark.asyncio
async def test_complete_batch_skips_already_settled_transfers(db_session):
    """Should skip transfers that were already completed individually."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    t1 = await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    t2 = await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 30_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    # Individually settle t1
    t1.status = "completed"
    t1.completed_at = datetime.now()
    await db_session.flush()
    await db_session.commit()

    # Batch completion should still work (skip t1, complete t2)
    completed = await service.complete_batch(
        batch_id=batch.id,
        paid_amount=80_000,  # Batch amount is frozen
    )

    assert completed.status == "paid"
    assert t2.status == "completed"
    # t1 was already completed before batch


@pytest.mark.asyncio
async def test_complete_batch_idempotent_when_already_paid(db_session):
    """Should return existing batch without error when called twice."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    completed1 = await service.complete_batch(batch_id=batch.id, paid_amount=50_000)
    completed2 = await service.complete_batch(batch_id=batch.id, paid_amount=50_000)

    assert completed1.id == completed2.id
    assert completed2.status == "paid"


@pytest.mark.asyncio
async def test_complete_batch_rejects_cancelled_batch(db_session):
    """Should raise ValueError when trying to complete a cancelled batch."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    await service.cancel_batch(batch.id)

    with pytest.raises(ValueError, match="Cannot complete batch"):
        await service.complete_batch(batch_id=batch.id, paid_amount=50_000)


@pytest.mark.asyncio
async def test_cancel_batch_sets_status_to_cancelled(db_session):
    """Should cancel a pending batch."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    cancelled = await service.cancel_batch(batch.id)
    assert cancelled.status == "cancelled"


@pytest.mark.asyncio
async def test_cancel_batch_allows_new_batch_for_same_pair(db_session):
    """After cancellation, a new batch can be created for the same pair."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch1 = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    await service.cancel_batch(batch1.id)

    # Should be able to create a new batch
    batch2 = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    assert batch2.id != batch1.id
    assert batch2.status == "pending"


@pytest.mark.asyncio
async def test_complete_batch_manual_by_creditor(db_session):
    """Manual confirm: creditor confirms receipt of payment."""
    from app.services.settlements.service import SettlementService

    tenant_id = uuid.uuid4()
    debtor = await _create_member(db_session, tenant_id, "Debtor")
    creditor = await _create_member(db_session, tenant_id, "Creditor")

    await _create_pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    # Creditor manually confirms
    completed = await service.complete_batch(
        batch_id=batch.id,
        paid_amount=50_000,
    )

    assert completed.status == "paid"
