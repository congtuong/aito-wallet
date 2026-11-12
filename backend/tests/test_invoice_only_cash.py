"""Cash recording only ever lands on invoice debt.

`POST /payments` used to mint a completed top-up credit when the member owed
nothing (or for the excess). It is now constrained to debt that a closed
cash-out created; a pending row with no invoice behind it cannot be paid either.
"""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.transfers.service import TransferService
from tests.conftest import create_closed_invoice


async def _club(db_session: AsyncSession):
    tenant = Tenant(id=uuid.uuid4(), name="Club", invite_code="INV1")
    db_session.add(tenant)
    await db_session.flush()
    admin = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Admin", role="admin", balance=0
    )
    payer = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Payer", balance=0)
    creditor = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Creditor", balance=0
    )
    db_session.add_all([admin, payer, creditor])
    await db_session.flush()
    return tenant, admin, payer, creditor


async def _post_cash(client, tenant, admin, payer, amount):
    from courtpay.main import app
    from courtpay.shared.dependencies import get_admin_member

    async def _as_admin():
        return admin

    app.dependency_overrides[get_admin_member] = _as_admin
    try:
        return await client.post(
            f"/api/tenants/{tenant.id}/payments",
            json={"member_id": str(payer.id), "amount": amount},
        )
    finally:
        app.dependency_overrides.pop(get_admin_member, None)


@pytest.mark.asyncio
async def test_cash_without_an_invoice_is_refused(client, db_session):
    tenant, admin, payer, _creditor = await _club(db_session)

    response = await _post_cash(client, tenant, admin, payer, 80_000)

    assert response.status_code == 400, response.text
    assert "No outstanding invoice debt" in response.json()["detail"]

    rows = (
        await db_session.execute(
            select(Transfer).where(Transfer.tenant_id == tenant.id)
        )
    ).scalars().all()
    assert rows == []
    await db_session.refresh(payer)
    assert payer.balance == 0


@pytest.mark.asyncio
async def test_orphan_pending_transfer_cannot_receive_cash(client, db_session):
    """A pending row with no cash-out behind it is not payable."""
    tenant, admin, payer, creditor = await _club(db_session)
    orphan = await TransferService(db_session).create(
        tenant_id=tenant.id,
        cash_out_id=None,
        from_id=payer.id,
        to_id=creditor.id,
        amount=100_000,
        created_by=payer.id,
        status="pending",
    )

    response = await _post_cash(client, tenant, admin, payer, 100_000)

    assert response.status_code == 400, response.text
    assert "No outstanding invoice debt" in response.json()["detail"]
    await db_session.refresh(orphan)
    assert orphan.status == "pending"
    assert orphan.paid_amount == 0


@pytest.mark.asyncio
async def test_cash_above_the_invoice_debt_is_refused(client, db_session):
    tenant, admin, payer, creditor = await _club(db_session)
    _cash_out, debt = await create_closed_invoice(
        db_session,
        tenant_id=tenant.id,
        paid_by_id=creditor.id,
        debtor_id=payer.id,
        total_amount=200_000,  # the debtor's share is 100_000
    )
    assert debt.amount == 100_000

    response = await _post_cash(client, tenant, admin, payer, 150_000)

    assert response.status_code == 400, response.text
    assert "exceeds the outstanding debt" in response.json()["detail"]
    await db_session.refresh(debt)
    assert debt.status == "pending"
    assert debt.paid_amount == 0


@pytest.mark.asyncio
async def test_cash_within_the_invoice_debt_settles_it(client, db_session):
    tenant, admin, payer, creditor = await _club(db_session)
    _cash_out, debt = await create_closed_invoice(
        db_session,
        tenant_id=tenant.id,
        paid_by_id=creditor.id,
        debtor_id=payer.id,
        total_amount=200_000,
    )

    response = await _post_cash(client, tenant, admin, payer, 100_000)

    assert response.status_code in (200, 201), response.text
    await db_session.refresh(debt)
    assert debt.status == "completed"
    assert debt.paid_amount == 100_000
