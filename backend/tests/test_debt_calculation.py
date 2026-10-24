"""Tests for DebtCalculationService — TDD RED→GREEN→REFACTOR.

Covers pairwise net debt calculation using only pending/progressing transfers.
"""

import uuid
from datetime import datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.debt_calculation.service import DebtCalculationService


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
async def test_pairwise_net_debts_basic(db_session):
    """A->B 50k, B->A 30k → net A->B 20k."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    await _create_pending_transfer(db_session, tenant_id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant_id, member_b.id, member_a.id, 30_000)
    await db_session.commit()

    service = DebtCalculationService(db_session)
    result = await service.get_pairwise_net_debts(tenant_id)

    assert len(result) == 1
    assert result[0].from_member_id == member_a.id
    assert result[0].to_member_id == member_b.id
    assert result[0].net_amount == 20_000
    assert result[0].from_member_name == "Alice"
    assert result[0].to_member_name == "Bob"


@pytest.mark.asyncio
async def test_pairwise_net_debts_no_reverse(db_session):
    """A->B 20k only → net A->B 20k."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    await _create_pending_transfer(db_session, tenant_id, member_a.id, member_b.id, 20_000)
    await db_session.commit()

    service = DebtCalculationService(db_session)
    result = await service.get_pairwise_net_debts(tenant_id)

    assert len(result) == 1
    assert result[0].from_member_id == member_a.id
    assert result[0].to_member_id == member_b.id
    assert result[0].net_amount == 20_000


@pytest.mark.asyncio
async def test_pairwise_net_debts_balanced(db_session):
    """A->B 50k, B->A 50k → no net debt."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    await _create_pending_transfer(db_session, tenant_id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant_id, member_b.id, member_a.id, 50_000)
    await db_session.commit()

    service = DebtCalculationService(db_session)
    result = await service.get_pairwise_net_debts(tenant_id)

    assert len(result) == 0


@pytest.mark.asyncio
async def test_pairwise_net_debts_multiple_pairs(db_session):
    """A->B 50k, B->A 30k, B->C 20k → A->B 20k, B->C 20k."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")
    member_c = await _create_member(db_session, tenant_id, "Charlie")

    await _create_pending_transfer(db_session, tenant_id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant_id, member_b.id, member_a.id, 30_000)
    await _create_pending_transfer(db_session, tenant_id, member_b.id, member_c.id, 20_000)
    await db_session.commit()

    service = DebtCalculationService(db_session)
    result = await service.get_pairwise_net_debts(tenant_id)

    assert len(result) == 2
    debts = {(r.from_member_id, r.to_member_id): r.net_amount for r in result}
    assert debts[(member_a.id, member_b.id)] == 20_000
    assert debts[(member_b.id, member_c.id)] == 20_000


@pytest.mark.asyncio
async def test_pairwise_net_debts_ignores_completed(db_session):
    """Completed transfers should not count toward net debt."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")
    member_b = await _create_member(db_session, tenant_id, "Bob")

    await _create_pending_transfer(db_session, tenant_id, member_a.id, member_b.id, 50_000)
    transfer = await _create_pending_transfer(
        db_session, tenant_id, member_a.id, member_b.id, 30_000
    )
    transfer.status = "completed"
    await db_session.flush()
    await db_session.commit()

    service = DebtCalculationService(db_session)
    result = await service.get_pairwise_net_debts(tenant_id)

    assert len(result) == 1
    assert result[0].net_amount == 50_000  # Only pending counted


@pytest.mark.asyncio
async def test_pairwise_net_debts_ignores_topups(db_session):
    """Transfers with from_member_id=None (topups) should be excluded."""
    tenant_id = uuid.uuid4()
    member_a = await _create_member(db_session, tenant_id, "Alice")

    topup = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=None,
        to_member_id=member_a.id,
        amount=100_000,
        description="topup",
        created_by=member_a.id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db_session.add(topup)
    await db_session.commit()

    service = DebtCalculationService(db_session)
    result = await service.get_pairwise_net_debts(tenant_id)

    assert len(result) == 0
