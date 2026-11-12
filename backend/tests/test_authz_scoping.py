"""Authorization edges found in the second audit round.

Each case is a privilege/ownership mistake that the happy-path tests missed:
leaving a tenant used to erase debts, a note id was trusted across tenants, a
foreign payer survived a PATCH that also carried a discount, and any member
could read every other member's deposits.
"""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out_note import CashOutNote
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cash_outs.notes_service import NotesService
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.tenants.service import TenantService
from courtpay.services.transfers.service import TransferService


async def _club(db_session: AsyncSession, code: str = "AZ1"):
    tenant = Tenant(id=uuid.uuid4(), name="Club", invite_code=code)
    db_session.add(tenant)
    await db_session.flush()
    owner = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Owner", role="owner", balance=0
    )
    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member", role="member", balance=0
    )
    db_session.add_all([owner, member])
    await db_session.flush()
    return tenant, owner, member


async def _expense(db_session: AsyncSession, tenant, payer, *participants):
    return await CashOutService(db_session).create(
        tenant_id=tenant.id,
        created_by=payer.id,
        paid_by=payer.id,
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 100_000,
                "participant_ids": [m.id for m in participants],
            }
        ],
    )


@pytest.mark.asyncio
async def test_leaving_with_a_debt_is_refused(db_session: AsyncSession):
    """A debtor cannot discharge the ledger by leaving the tenant."""
    tenant, owner, member = await _club(db_session)
    await TransferService(db_session).create(
        tenant_id=tenant.id,
        cash_out_id=None,
        from_id=member.id,
        to_id=owner.id,
        amount=50_000,
        created_by=member.id,
        status="pending",
    )

    with pytest.raises(ValueError, match="Settle your balance"):
        await TenantService(db_session).leave(member.id, tenant.id)

    await db_session.refresh(member)
    assert member.archived_at is None


@pytest.mark.asyncio
async def test_leaving_with_a_clean_balance_archives_the_membership(
    db_session: AsyncSession,
):
    tenant, _owner, member = await _club(db_session, "AZ2")

    await TenantService(db_session).leave(member.id, tenant.id)

    await db_session.refresh(member)
    assert member.archived_at is not None


@pytest.mark.asyncio
async def test_last_owner_cannot_leave_the_tenant_ownerless(db_session: AsyncSession):
    tenant, owner, _member = await _club(db_session, "AZ3")

    with pytest.raises(ValueError, match="last owner"):
        await TenantService(db_session).leave(owner.id, tenant.id)


@pytest.mark.asyncio
async def test_note_delete_is_bound_to_the_cash_out_in_the_path(
    db_session: AsyncSession,
):
    """An admin passing a foreign note id must not reach another expense's note."""
    tenant, owner, member = await _club(db_session, "AZ4")
    first = await _expense(db_session, tenant, owner, owner, member)
    second = await _expense(db_session, tenant, owner, owner, member)

    note = await NotesService(db_session).add_note(
        cash_out_id=first.id,
        author_member_id=member.id,
        content="first expense",
    )

    with pytest.raises(ValueError, match="Note not found"):
        await NotesService(db_session).delete_note(
            note_id=note.id,
            requester_member_id=owner.id,
            is_admin=True,
            cash_out_id=second.id,
        )

    still_there = (
        await db_session.execute(select(CashOutNote).where(CashOutNote.id == note.id))
    ).scalar_one_or_none()
    assert still_there is not None

    await NotesService(db_session).delete_note(
        note_id=note.id,
        requester_member_id=owner.id,
        is_admin=True,
        cash_out_id=first.id,
    )


@pytest.mark.asyncio
async def test_payer_outside_the_tenant_is_rejected_even_with_a_discount(
    db_session: AsyncSession,
):
    """`paid_by` must be validated whether or not another field rides along."""
    tenant, owner, member = await _club(db_session, "AZ5")
    service = CashOutService(db_session)
    cash_out = await _expense(db_session, tenant, owner, owner, member)

    with pytest.raises(ValueError, match="do not belong to the tenant"):
        await service.update(
            cash_out.id,
            actor_member_id=owner.id,
            paid_by=uuid.uuid4(),
            discount_amount=0,
        )

    await db_session.refresh(cash_out)
    assert cash_out.paid_by == owner.id


@pytest.mark.asyncio
async def test_payment_list_is_scoped_for_non_admins(
    client, db_session: AsyncSession
):
    """A member may not read another member's deposits."""
    from courtpay.main import app
    from courtpay.shared.dependencies import get_tenant_member
    from courtpay.services.transfers.service import TransferService

    tenant, owner, member = await _club(db_session, "AZ6")
    # The list holds top-up receipts (no sender); cash recording settles invoice
    # debt instead of minting them, so the rows are seeded.
    transfers = TransferService(db_session)
    for target, amount in ((member, 100_000), (owner, 700_000)):
        await transfers.create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=target.id,
            amount=amount,
            created_by=target.id,
            status="completed",
            source="webhook",
        )

    async def _as_member():
        return member

    app.dependency_overrides[get_tenant_member] = _as_member
    try:
        response = await client.get(
            f"/api/tenants/{tenant.id}/payments?member_id={owner.id}"
        )
    finally:
        app.dependency_overrides.pop(get_tenant_member, None)

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert [item["amount"] for item in items] == [100_000]
