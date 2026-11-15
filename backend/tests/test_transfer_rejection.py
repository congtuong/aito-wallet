"""Refusing a payment must not erase a debt.

A debt created by a closed shared expense was approved by the group; the
receiver saying "the money never arrived" says nothing about the debt. These
tests pin the two ways that used to make the charge disappear: the review
reject endpoint, and PATCHing the transfer to ``rejected``.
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
from courtpay.services.payments.service import PaymentService
from courtpay.services.payments.sepay import SePayParser
from courtpay.services.transfers.service import TransferService


async def _approve_to_close(service: CashOutService, cash_out):
    """Drive a pending cash-out through its participant majority."""
    current = await service.get_with_participants(cash_out.id)
    for member_id in list(current.voter_ids):
        current = await service.get_with_participants(cash_out.id)
        if current.status != "pending_approval":
            return current
        current = await service.cast_vote(cash_out.id, member_id, "approve")
    return await service.get_with_participants(cash_out.id)


async def _closed_expense(db_session: AsyncSession):
    """Three members, one closed 300k expense paid by john."""
    tenant = Tenant(id=uuid.uuid4(), name="Tenant", invite_code=f"t{uuid.uuid4().hex[:8]}")
    db_session.add(tenant)
    await db_session.flush()

    john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
    jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
    bob = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([john, jane, bob])
    await db_session.flush()

    service = CashOutService(db_session)
    cash_out = await service.create(
        tenant_id=tenant.id,
        created_by=john.id,
        paid_by=john.id,
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 300_000,
                "participant_ids": [john.id, jane.id, bob.id],
            }
        ],
    )
    await _approve_to_close(service, cash_out)

    rows = await db_session.execute(
        select(Transfer).where(
            Transfer.tenant_id == tenant.id, Transfer.cash_out_id.isnot(None)
        )
    )
    transfers = {t.from_member_id: t for t in rows.scalars().all()}
    return tenant, (john, jane, bob), transfers


@pytest.mark.asyncio
async def test_rejecting_a_claim_keeps_the_expense_debt(db_session: AsyncSession):
    """The receiver's refusal leaves the share owed instead of deleting it."""
    tenant, (john, jane, _bob), transfers = await _closed_expense(db_session)
    jane_transfer = transfers[jane.id]

    payment_service = PaymentService(db_session, SePayParser())
    rejected = await payment_service.reject(tenant.id, jane_transfer.id, john.id)

    assert rejected.status == "pending"
    await db_session.refresh(jane_transfer)
    assert jane_transfer.status == "pending"
    # Jane's share is still owed: -100_000, unchanged by the refusal.
    assert await recalculate(db_session, jane.id) == -100_000
    assert await recalculate(db_session, john.id) == 200_000


@pytest.mark.asyncio
async def test_receiver_cannot_refuse_an_expense_share(db_session: AsyncSession):
    """PATCHing an expense share to rejected is refused outright."""
    tenant, (john, jane, _bob), transfers = await _closed_expense(db_session)

    with pytest.raises(ValueError, match="approved shared expense"):
        await TransferService(db_session).update(
            tenant.id, transfers[jane.id].id, john.id, status="rejected"
        )

    assert await recalculate(db_session, jane.id) == -100_000


@pytest.mark.asyncio
async def test_receiver_can_still_refuse_a_manual_request(db_session: AsyncSession):
    """A request the members never agreed to stays refusable."""
    tenant, (john, jane, _bob), _transfers = await _closed_expense(db_session)

    manual = await TransferService(db_session).create(
        tenant_id=tenant.id,
        cash_out_id=None,
        from_id=jane.id,
        to_id=john.id,
        amount=50_000,
        description="Loan",
        status="pending",
        created_by=jane.id,
    )

    refused = await TransferService(db_session).update(
        tenant.id, manual.id, john.id, status="rejected"
    )

    assert refused.status == "rejected"
