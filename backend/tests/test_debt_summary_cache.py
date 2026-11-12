"""Closing an expense must invalidate the cached debt summary.

The summary is cached per tenant for ten minutes. Closing an expense is what
creates the debts it reports, so a close that skips invalidation left the app
saying "no debts" right after a bill was settled.
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cache.service import InMemoryCacheService
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.transfers.service import TransferService


async def _approve_to_close(service: CashOutService, cash_out):
    current = await service.get_with_participants(cash_out.id)
    for member_id in list(current.voter_ids):
        current = await service.get_with_participants(cash_out.id)
        if current.status != "pending_approval":
            return current
        current = await service.cast_vote(cash_out.id, member_id, "approve")
    return await service.get_with_participants(cash_out.id)


@pytest.mark.asyncio
async def test_closing_a_cash_out_refreshes_the_debt_summary(db_session: AsyncSession):
    cache = InMemoryCacheService()

    tenant = Tenant(id=uuid.uuid4(), name="Tenant", invite_code=f"t{uuid.uuid4().hex[:8]}")
    db_session.add(tenant)
    await db_session.flush()

    john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
    jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
    db_session.add_all([john, jane])
    await db_session.flush()

    cash_out_service = CashOutService(db_session, cache=cache)
    transfer_service = TransferService(db_session, cache=cache)

    cash_out = await cash_out_service.create(
        tenant_id=tenant.id,
        created_by=john.id,
        paid_by=john.id,
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 200_000,
                "participant_ids": [john.id, jane.id],
            }
        ],
    )

    # Prime the cache while nothing is owed.
    empty = await transfer_service.get_debt_summary(tenant.id)
    assert empty["total_pending_amount"] == 0

    await _approve_to_close(cash_out_service, cash_out)

    fresh = await transfer_service.get_debt_summary(tenant.id)
    assert fresh["total_pending_amount"] == 100_000
    assert fresh["pending_count"] == 1
