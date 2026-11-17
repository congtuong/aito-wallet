"""The debt summary exposes the signed balance, not only clamped credit."""

import uuid
from datetime import datetime

import pytest

from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.transfers.port import new_transfer_service


async def _member(db, tenant_id, name):
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name=name,
        balance=0,
        joined_at=datetime.now(),
    )
    db.add(member)
    await db.flush()
    return member


def _transfer(tenant_id, from_id, to_id, amount, paid):
    return Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=from_id,
        to_member_id=to_id,
        amount=amount,
        paid_amount=paid,
        status="partially_paid" if 0 < paid < amount else "pending",
        description="test",
        created_by=from_id,
        settlement_method="manual",
        source="manual",
    )


@pytest.mark.asyncio
async def test_summary_keeps_negative_and_zero_signed_balance(db_session):
    tenant_id = uuid.uuid4()
    a = await _member(db_session, tenant_id, "A")
    b = await _member(db_session, tenant_id, "B")
    # Incoming 30k; outgoing 50k with 10k paid -> signed -10k, remaining 40k.
    db_session.add_all(
        [
            _transfer(tenant_id, b.id, a.id, 30_000, 0),
            _transfer(tenant_id, a.id, b.id, 50_000, 10_000),
        ]
    )
    await db_session.flush()
    service = new_transfer_service(db_session)
    summary = await service.get_debt_summary(tenant_id, a.id)
    assert summary["my_balance"] == -10_000
    assert summary["my_credit"] == 0
    assert summary["my_remaining_amount"] == 40_000
    from courtpay.services.members.balance import incoming_credit

    assert await incoming_credit(db_session, a.id) == 30_000


@pytest.mark.asyncio
async def test_summary_zero_net_is_zero_not_negative_credit(db_session):
    tenant_id = uuid.uuid4()
    a = await _member(db_session, tenant_id, "A")
    b = await _member(db_session, tenant_id, "B")
    db_session.add_all(
        [
            _transfer(tenant_id, b.id, a.id, 40_000, 0),
            _transfer(tenant_id, a.id, b.id, 40_000, 0),
        ]
    )
    await db_session.flush()
    service = new_transfer_service(db_session)
    summary = await service.get_debt_summary(tenant_id, a.id)
    assert summary["my_balance"] == 0
    assert summary["my_credit"] == 0
