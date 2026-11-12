"""A bill smaller than the group must still close.

Splitting 2 VND across five people leaves some shares at zero. Closing used to
create a transfer per split and the transfer service rejected the zero ones, so
the cash-out could never close. It now skips them: nothing is owed on that
split, and the payer still fronts the whole amount.
"""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.transfer import Transfer
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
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


async def _group(db_session: AsyncSession, size: int):
    tenant = Tenant(id=uuid.uuid4(), name="Tiny", invite_code=f"t{uuid.uuid4().hex[:8]}")
    db_session.add(tenant)
    await db_session.flush()
    members = [
        TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name=f"M{i}", balance=0)
        for i in range(size)
    ]
    db_session.add_all(members)
    await db_session.flush()
    return tenant, members


async def _closing_transfers(db_session: AsyncSession, cash_out_id) -> list[Transfer]:
    rows = await db_session.execute(
        select(Transfer).where(Transfer.cash_out_id == cash_out_id)
    )
    return list(rows.scalars().all())


@pytest.mark.asyncio
async def test_two_vnd_five_way_equal_split_closes(db_session: AsyncSession):
    """2 VND across five people: 1+1+0+0+0 must close with one transfer."""
    tenant, members = await _group(db_session, 5)
    payer = members[0]
    service = CashOutService(db_session)

    cash_out = await service.create(
        tenant_id=tenant.id,
        created_by=payer.id,
        paid_by=payer.id,
        title="Two dong",
        category="other",
        line_items_data=[
            {
                "description": "Penny",
                "quantity": 1,
                "unit_price": 2,
                "participant_ids": [m.id for m in members],
            }
        ],
    )

    closed = await _approve_to_close(service, cash_out)
    assert closed.status == "closed"

    transfers = await _closing_transfers(db_session, cash_out.id)
    assert len(transfers) == 1  # the two zero-share members own nothing
    assert transfers[0].amount == 1
    assert transfers[0].to_member_id == payer.id
    # The payer fronted 2 VND and owes their own 1 VND share, so only the
    # other 1 VND shows up as a credit.
    assert await recalculate(db_session, payer.id) == 1
    debtors = [m for m in members if m.id != payer.id]
    debts = [await recalculate(db_session, m.id) for m in debtors]
    assert sorted(debts) == [-1, 0, 0, 0]


@pytest.mark.asyncio
async def test_percentage_zero_share_participant_gets_no_transfer(db_session: AsyncSession):
    """[0,26,26,26,22] on 2 VND: only the two 1-VND shares become debts."""
    tenant, members = await _group(db_session, 5)
    payer = members[0]
    service = CashOutService(db_session)
    percentages = {str(m.id): pct for m, pct in zip(members, [0, 26, 26, 26, 22])}

    cash_out = await service.create(
        tenant_id=tenant.id,
        created_by=payer.id,
        paid_by=payer.id,
        title="Percentage",
        category="other",
        line_items_data=[
            {
                "description": "Penny",
                "quantity": 1,
                "unit_price": 2,
                "split_type": "percentage",
                "participant_ids": [m.id for m in members],
                "percentages": percentages,
            }
        ],
    )

    closed = await _approve_to_close(service, cash_out)
    assert closed.status == "closed"

    transfers = await _closing_transfers(db_session, cash_out.id)
    assert sorted(t.amount for t in transfers) == [1, 1]
    assert all(t.amount > 0 for t in transfers)
    # Nobody owes a negative or zero share.
    assert await recalculate(db_session, payer.id) == 2
