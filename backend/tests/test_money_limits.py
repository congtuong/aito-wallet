"""Money must fail as validation, not as a database overflow.

Amounts are stored in ``int4`` columns. Before these guards, a value above
2,147,483,647 reached the INSERT and the driver raised — the caller saw a 500
instead of a message, and the traceback carried the SQL.
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.transfers.service import TransferService
from courtpay.shared.money import MAX_LINE_QUANTITY, MAX_VND


async def _club(db_session: AsyncSession):
    tenant = Tenant(id=uuid.uuid4(), name="Club", invite_code="LIM1")
    db_session.add(tenant)
    await db_session.flush()
    payer = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Payer", balance=0)
    friend = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Friend", balance=0)
    admin = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Admin", role="admin", balance=0
    )
    db_session.add_all([payer, friend, admin])
    await db_session.flush()
    return tenant, payer, friend, admin


@pytest.mark.asyncio
async def test_transfer_above_the_ledger_limit_is_rejected(db_session: AsyncSession):
    tenant, payer, friend, admin = await _club(db_session)

    with pytest.raises(ValueError, match="exceeds the maximum"):
        await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=payer.id,
            to_id=friend.id,
            amount=MAX_VND + 1,
            created_by=payer.id,
            status="pending",
        )


@pytest.mark.asyncio
async def test_transfer_at_the_limit_is_accepted(db_session: AsyncSession):
    tenant, payer, friend, admin = await _club(db_session)

    transfer = await TransferService(db_session).create(
        tenant_id=tenant.id,
        cash_out_id=None,
        from_id=payer.id,
        to_id=friend.id,
        amount=MAX_VND,
        created_by=payer.id,
        status="pending",
    )

    assert transfer.amount == MAX_VND


@pytest.mark.asyncio
async def test_cash_out_unit_price_above_the_limit_is_rejected(db_session: AsyncSession):
    tenant, payer, friend, admin = await _club(db_session)

    with pytest.raises(ValueError, match="exceeds the maximum"):
        await CashOutService(db_session).create(
            tenant_id=tenant.id,
            created_by=payer.id,
            paid_by=payer.id,
            title="Absurd",
            category="booking",
            line_items_data=[
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": MAX_VND + 1,
                    "participant_ids": [payer.id, friend.id],
                }
            ],
        )


@pytest.mark.asyncio
async def test_subtotal_overflow_is_rejected(db_session: AsyncSession):
    """quantity * unit_price is what gets stored; the product must fit too."""
    tenant, payer, friend, admin = await _club(db_session)

    with pytest.raises(ValueError, match="exceeds the maximum"):
        await CashOutService(db_session).create(
            tenant_id=tenant.id,
            created_by=payer.id,
            paid_by=payer.id,
            title="Overflow",
            category="booking",
            line_items_data=[
                {
                    "description": "Court",
                    "quantity": 2,
                    "unit_price": MAX_VND,
                    "participant_ids": [payer.id, friend.id],
                }
            ],
        )


@pytest.mark.asyncio
async def test_quantity_above_the_limit_is_rejected(db_session: AsyncSession):
    tenant, payer, friend, admin = await _club(db_session)

    with pytest.raises(ValueError, match="quantity"):
        await CashOutService(db_session).create(
            tenant_id=tenant.id,
            created_by=payer.id,
            paid_by=payer.id,
            title="Count",
            category="booking",
            line_items_data=[
                {
                    "description": "Shuttle",
                    "quantity": MAX_LINE_QUANTITY + 1,
                    "unit_price": 1000,
                    "participant_ids": [payer.id, friend.id],
                }
            ],
        )


@pytest.mark.asyncio
async def test_amount_update_above_the_limit_is_rejected(db_session: AsyncSession):
    tenant, payer, friend, admin = await _club(db_session)
    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant.id,
        cash_out_id=None,
        from_id=payer.id,
        to_id=friend.id,
        amount=50_000,
        created_by=payer.id,
        status="pending",
    )

    with pytest.raises(ValueError, match="exceeds the maximum"):
        await service.update(tenant.id, transfer.id, admin.id, amount=MAX_VND + 1)
