"""Handing an expense to another payer must move the credit with it.

An expense can be fronted by someone who is not a participant (the treasurer
pays for the group). When ownership moves, the resync repoints the debts to the
new payer, so the old payer's credit has to be recomputed — otherwise they keep
a balance they no longer hold and the new payer is never credited.
"""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.members.balance import recalculate


async def _approve_to_close(service: CashOutService, cash_out):
    current = await service.get_with_participants(cash_out.id)
    for member_id in list(current.voter_ids):
        current = await service.get_with_participants(cash_out.id)
        if current.status != "pending_approval":
            return current
        current = await service.cast_vote(cash_out.id, member_id, "approve")
    return await service.get_with_participants(cash_out.id)


@pytest.mark.asyncio
async def test_ownership_transfer_clears_the_previous_payers_credit(
    db_session: AsyncSession,
):
    tenant = Tenant(id=uuid.uuid4(), name="Club", invite_code=f"t{uuid.uuid4().hex[:8]}")
    db_session.add(tenant)
    await db_session.flush()

    treasurer = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Treasurer", balance=0)
    an = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="An", balance=0)
    binh = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Binh", balance=0)
    db_session.add_all([treasurer, an, binh])
    await db_session.flush()

    service = CashOutService(db_session)
    # The treasurer fronts the court fee but does not play that day.
    cash_out = await service.create(
        tenant_id=tenant.id,
        created_by=treasurer.id,
        paid_by=treasurer.id,
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 200_000,
                "participant_ids": [an.id, binh.id],
            }
        ],
    )
    await _approve_to_close(service, cash_out)

    assert await recalculate(db_session, treasurer.id) == 200_000
    assert await recalculate(db_session, an.id) == -100_000
    assert await recalculate(db_session, binh.id) == -100_000

    await service.transfer_ownership(cash_out.id, treasurer.id, an.id)

    # Persisted balances, not just the recomputed ones: the old payer must be
    # written back to zero and the new payer credited.
    await db_session.refresh(treasurer)
    await db_session.refresh(an)
    await db_session.refresh(binh)
    assert treasurer.balance == 0
    assert an.balance == 100_000
    assert binh.balance == -100_000

    rows = await db_session.execute(
        select(Transfer).where(Transfer.cash_out_id == cash_out.id)
    )
    transfers = list(rows.scalars().all())
    open_transfers = [t for t in transfers if t.status in ("pending", "progressing")]
    # Exactly one debt survives: binh owes the new payer. The old an -> treasurer
    # row is withdrawn because An is now the payer of their own share.
    assert len(open_transfers) == 1
    assert open_transfers[0].from_member_id == binh.id
    assert open_transfers[0].to_member_id == an.id
    assert open_transfers[0].amount == 100_000
