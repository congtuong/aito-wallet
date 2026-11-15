"""A cash-out closes only with a majority of its participants."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut
from courtpay.models.notification_action_token import NotificationActionToken
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.cash_outs.service import CashOutService


async def _make_group(
    db: AsyncSession, count: int = 3, *, role: str = "member"
) -> tuple[Tenant, list[TenantMember]]:
    tenant = Tenant(
        id=uuid.uuid4(),
        name=f"T-{uuid.uuid4().hex[:6]}",
        invite_code=uuid.uuid4().hex[:11],
        share_token=str(uuid.uuid4()),
    )
    db.add(tenant)
    await db.flush()
    members = [
        TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            name=f"M{i}",
            balance=0,
            role=role if i == 0 else "member",
        )
        for i in range(count)
    ]
    db.add_all(members)
    await db.flush()
    return tenant, members


async def _create(
    service: CashOutService,
    tenant: Tenant,
    payer: TenantMember,
    participants: list[TenantMember],
    amount: int = 100000,
) -> CashOut:
    return await service.create(
        tenant_id=tenant.id,
        created_by=payer.id,
        paid_by=payer.id,
        title="Approval test",
        category="booking",
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": amount,
                "participant_ids": [m.id for m in participants],
            }
        ],
    )


async def _transfers(db: AsyncSession, cash_out: CashOut) -> list[Transfer]:
    stmt = select(Transfer).where(Transfer.cash_out_id == cash_out.id)
    return list((await db.execute(stmt)).scalars().all())


@pytest.mark.asyncio
async def test_create_waits_for_approval_and_creates_no_debt(db_session: AsyncSession):
    tenant, (payer, other, third) = await _make_group(db_session)
    service = CashOutService(db_session)

    cash_out = await _create(service, tenant, payer, [payer, other, third])

    assert cash_out.status == "pending_approval"
    assert cash_out.approvals_required == 2
    assert cash_out.approvals_count == 0
    assert await _transfers(db_session, cash_out) == []

    # A wrong payer/participant combination is not a debt yet.
    await db_session.refresh(other)
    assert other.balance == 0


@pytest.mark.asyncio
async def test_majority_approval_closes_and_creates_transfers(db_session: AsyncSession):
    tenant, (payer, other, third) = await _make_group(db_session)
    service = CashOutService(db_session)
    cash_out = await _create(service, tenant, payer, [payer, other, third], amount=90000)

    after_one = await service.cast_vote(cash_out.id, payer.id, "approve")
    assert after_one.status == "pending_approval"
    assert after_one.approvals_count == 1
    assert await _transfers(db_session, cash_out) == []

    after_two = await service.cast_vote(cash_out.id, other.id, "approve")
    assert after_two.status == "closed"
    transfers = await _transfers(db_session, cash_out)
    assert len(transfers) == 2  # other and third owe the payer
    assert {t.from_member_id for t in transfers} == {other.id, third.id}
    assert all(t.to_member_id == payer.id for t in transfers)

    await db_session.refresh(other)
    await db_session.refresh(third)
    assert other.balance == -30000
    assert third.balance == -30000


@pytest.mark.asyncio
async def test_non_voter_cannot_vote(db_session: AsyncSession):
    tenant, members = await _make_group(db_session, count=4)
    payer, other, third, outsider = members
    service = CashOutService(db_session)
    cash_out = await _create(service, tenant, payer, [payer, other, third])

    with pytest.raises(ValueError, match="Only participants"):
        await service.cast_vote(cash_out.id, outsider.id, "approve")


@pytest.mark.asyncio
async def test_duplicate_vote_updates_the_decision(db_session: AsyncSession):
    tenant, (payer, other, third) = await _make_group(db_session)
    service = CashOutService(db_session)
    cash_out = await _create(service, tenant, payer, [payer, other, third])

    await service.cast_vote(cash_out.id, payer.id, "approve")
    changed = await service.cast_vote(cash_out.id, payer.id, "reject")
    assert changed.approvals_count == 0
    assert changed.rejections_count == 1
    assert changed.status == "pending_approval"


@pytest.mark.asyncio
async def test_majority_rejection_cancels_without_transfers(db_session: AsyncSession):
    tenant, (payer, other, third) = await _make_group(db_session)
    service = CashOutService(db_session)
    cash_out = await _create(service, tenant, payer, [payer, other, third])

    await service.cast_vote(cash_out.id, payer.id, "reject")
    cancelled = await service.cast_vote(cash_out.id, other.id, "reject")

    assert cancelled.status == "cancelled"
    assert await _transfers(db_session, cash_out) == []
    tokens = list(
        (
            await db_session.execute(
                select(NotificationActionToken).where(
                    NotificationActionToken.target_id == cash_out.id
                )
            )
        ).scalars()
    )
    assert tokens and all(row.revoked_at is not None for row in tokens)
    await db_session.refresh(third)
    assert third.balance == 0


@pytest.mark.asyncio
async def test_close_requires_majority_but_admin_can_override(db_session: AsyncSession):
    tenant, (payer, other, third) = await _make_group(db_session)
    admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Admin",
        balance=0,
        role="admin",
    )
    db_session.add(admin)
    await db_session.flush()

    service = CashOutService(db_session)
    cash_out = await _create(service, tenant, payer, [payer, other, third])

    with pytest.raises(ValueError, match="Approval required"):
        await service.close(cash_out.id, payer.id)

    overridden = await service.close(cash_out.id, admin.id)
    assert overridden.status == "closed"
    assert len(await _transfers(db_session, cash_out)) == 2


@pytest.mark.asyncio
async def test_edit_resets_votes(db_session: AsyncSession):
    tenant, (payer, other, third) = await _make_group(db_session)
    service = CashOutService(db_session)
    cash_out = await _create(service, tenant, payer, [payer, other, third])

    voted = await service.cast_vote(cash_out.id, payer.id, "approve")
    assert voted.approvals_count == 1

    edited = await service.update(cash_out.id, title="Edited")
    assert edited.status == "pending_approval"
    assert edited.approvals_count == 0
    assert edited.rejections_count == 0


@pytest.mark.asyncio
async def test_sole_payer_closes_immediately(db_session: AsyncSession):
    tenant, (payer, _other, _third) = await _make_group(db_session)
    service = CashOutService(db_session)

    cash_out = await _create(service, tenant, payer, [payer])
    assert cash_out.status == "closed"
    assert await _transfers(db_session, cash_out) == []


@pytest.mark.asyncio
async def test_legacy_open_cash_out_still_closes(db_session: AsyncSession):
    tenant, (payer, other, _third) = await _make_group(db_session)
    service = CashOutService(db_session)
    cash_out = await _create(service, tenant, payer, [payer, other])

    # Rows created before the approval model are `open`.
    cash_out.status = "open"
    await db_session.flush()

    closed = await service.close(cash_out.id, payer.id)
    assert closed.status == "closed"
    assert len(await _transfers(db_session, cash_out)) == 1


@pytest.mark.asyncio
async def test_delete_pending_cash_out_without_lazy_io(db_session: AsyncSession):
    tenant, (payer, other, third) = await _make_group(db_session)
    service = CashOutService(db_session)
    cash_out = await _create(service, tenant, payer, [payer, other, third])

    assert await service.delete(cash_out.id) is True
    assert (
        await db_session.execute(select(CashOut).where(CashOut.id == cash_out.id))
    ).scalar_one_or_none() is None
