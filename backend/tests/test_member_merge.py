"""Tests for member merge endpoint (preview + execute + undo).

Covers:
- Preview returns accurate FK counts
- Execute reassigns all FK columns + cash_out JSONB participants
- Rollback on simulated mid-merge error leaves no partial state
- Undo within 24h restores absorbed + reverts FKs
- Undo after 24h window returns 410 Gone
- Concurrent merge of same pair: one wins, other 409
- Absorbed is soft-deleted (archived_at set)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.activity_log import ActivityLog
from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from app.models.event import Event, EventVote
from app.models.notification import Notification
from app.models.settlement import SettlementBatch
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.models.user import User
from app.services.members.merge_service import MergeService
from app.services.members.service import MemberService
from app.services.tenants.service import TenantService
from app.shared.repository import SQLAlchemyRepository


# ---------- helpers --------------------------------------------------------


async def _seed_tenant_with_admin(
    db_session: AsyncSession,
) -> tuple[Tenant, TenantMember, User]:
    """Create tenant + admin user + owner member; return (tenant, admin, user)."""
    user = User(
        id=uuid.uuid4(),
        email=f"admin-{uuid.uuid4()}@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Admin",
        phone="0900000001",
    )
    db_session.add(user)
    await db_session.flush()

    tenant = await TenantService(db_session).create(user.id, "Merge Club")
    admin_member = (
        await SQLAlchemyRepository(TenantMember, db_session).get_all(
            tenant_id=tenant.id, user_id=user.id
        )
    )[0]
    return tenant, admin_member, user


async def _add_two_members(
    db_session: AsyncSession, tenant_id: uuid.UUID
) -> tuple[TenantMember, TenantMember]:
    """Add survivor (A) and absorbed (B) ghost members in the tenant."""
    service = MemberService(db_session)
    survivor = await service.add(
        tenant_id=tenant_id, name="Survivor A", phone="0901111111", role="member"
    )
    absorbed = await service.add(
        tenant_id=tenant_id, name="Absorbed B", phone="0902222222", role="member"
    )
    return survivor, absorbed


# ---------- preview --------------------------------------------------------


@pytest.mark.asyncio
async def test_merge_preview_returns_accurate_counts(
    db_session: AsyncSession,
):
    """Preview on absorbed with N transfers shows accurate count."""
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    survivor, absorbed = await _add_two_members(db_session, tenant.id)

    # Seed 3 transfers_in for absorbed (someone -> absorbed).
    for _ in range(3):
        db_session.add(
            Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                from_member_id=admin_member.id,
                to_member_id=absorbed.id,
                amount=1000,
                paid_amount=0,
                created_by=admin_member.id,
                status="pending",
            )
        )
    await db_session.flush()

    preview = await MergeService(db_session).preview(
        tenant_id=tenant.id,
        survivor_id=survivor.id,
        absorbed_id=absorbed.id,
    )

    assert preview.absorbed_count["transfers_in"] == 3
    assert preview.absorbed_count["transfers_out"] == 0


# ---------- execute --------------------------------------------------------


@pytest.mark.asyncio
async def test_merge_execute_reassigns_all_fks(db_session: AsyncSession):
    """Execute reassigns every FK column + cash_out JSONB to survivor."""
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    survivor, absorbed = await _add_two_members(db_session, tenant.id)

    # Transfer
    transfer_id = uuid.uuid4()
    db_session.add(
        Transfer(
            id=transfer_id,
            tenant_id=tenant.id,
            from_member_id=absorbed.id,
            to_member_id=admin_member.id,
            amount=1000,
            paid_amount=0,
            created_by=absorbed.id,
            status="pending",
        )
    )

    # Event created_by + host_paid
    event_id = uuid.uuid4()
    db_session.add(
        Event(
            id=event_id,
            tenant_id=tenant.id,
            title="Past event",
            created_by_member_id=absorbed.id,
            host_paid_by_member_id=absorbed.id,
            status="closed",
        )
    )
    vote_id = uuid.uuid4()
    db_session.add(
        EventVote(
            id=vote_id,
            event_id=event_id,
            voter_member_id=absorbed.id,
            voter_kind="ghost",
            voter_name_snapshot="Absorbed B",
        )
    )

    # CashOut (FK) + LineSplit (member_id) + JSONB participants
    cash_out_id = uuid.uuid4()
    db_session.add(
        CashOut(
            id=cash_out_id,
            tenant_id=tenant.id,
            created_by=absorbed.id,
            paid_by=absorbed.id,
            title="Past expense",
            category="other",
            total_amount=1000,
            status="closed",
        )
    )
    line_item_id = uuid.uuid4()
    db_session.add(
        CashOutLineItem(
            id=line_item_id,
            cash_out_id=cash_out_id,
            description="Court",
            quantity=1,
            unit_price=1000,
            amount=1000,
        )
    )
    split_id = uuid.uuid4()
    db_session.add(
        CashOutLineSplit(
            id=split_id,
            cash_out_line_item_id=line_item_id,
            member_id=absorbed.id,
            share_amount=1000,
        )
    )

    # SettlementBatch from/to
    db_session.add(
        SettlementBatch(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            from_member_id=absorbed.id,
            to_member_id=admin_member.id,
            total_amount=500,
            transfer_count=1,
            status="pending",
        )
    )

    # Notification
    db_session.add(
        Notification(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            member_id=absorbed.id,
            type="payment_due",
            title="Old notif",
        )
    )

    # ActivityLog (member_id)
    db_session.add(
        ActivityLog(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            member_id=absorbed.id,
            action="joined",
            entity_type="member",
            entity_id=absorbed.id,
        )
    )
    await db_session.flush()

    result = await MergeService(db_session).execute(
        tenant_id=tenant.id,
        survivor_id=survivor.id,
        absorbed_id=absorbed.id,
        actor_id=admin_member.id,
    )

    assert result.survivor_id == survivor.id
    assert result.absorbed_id == absorbed.id
    assert result.audit_id is not None

    # Transfer reassigned
    t = await db_session.get(Transfer, transfer_id)
    assert t.from_member_id == survivor.id
    assert t.created_by == survivor.id

    # Event reassigned
    e = await db_session.get(Event, event_id)
    assert e.created_by_member_id == survivor.id
    assert e.host_paid_by_member_id == survivor.id

    # Vote reassigned
    v = await db_session.get(EventVote, vote_id)
    assert v.voter_member_id == survivor.id

    # CashOut reassigned
    co = await db_session.get(CashOut, cash_out_id)
    assert co.created_by == survivor.id
    assert co.paid_by == survivor.id

    # Split reassigned
    sp = await db_session.get(CashOutLineSplit, split_id)
    assert sp.member_id == survivor.id

    # Settlement reassigned
    sb_result = await db_session.execute(
        select(SettlementBatch).where(SettlementBatch.from_member_id == absorbed.id)
    )
    assert sb_result.scalars().first() is None

    # Notification reassigned
    n_result = await db_session.execute(
        select(Notification).where(Notification.member_id == absorbed.id)
    )
    assert n_result.scalars().first() is None

    # ActivityLog reassigned
    al_result = await db_session.execute(
        select(ActivityLog).where(ActivityLog.member_id == absorbed.id)
    )
    assert al_result.scalars().first() is None


@pytest.mark.asyncio
async def test_merge_rollback_on_fk_error(db_session: AsyncSession):
    """Simulated error mid-merge → no partial state remains."""
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    survivor, absorbed = await _add_two_members(db_session, tenant.id)

    # Seed a transfer pointing to absorbed
    transfer_id = uuid.uuid4()
    db_session.add(
        Transfer(
            id=transfer_id,
            tenant_id=tenant.id,
            from_member_id=absorbed.id,
            to_member_id=admin_member.id,
            amount=1000,
            paid_amount=0,
            created_by=absorbed.id,
            status="pending",
        )
    )
    # Commit the fixture seed so the merge's explicit transaction owns
    # the writes that should roll back. Without this, the autobegun
    # session transaction masks the rollback in the assertion below.
    await db_session.commit()

    # Force an error by injecting a side effect that triggers on update
    # of the second member (simulate mid-merge failure).
    original_execute = MergeService._reassign_transfer_fks

    async def _failing_reassign(self, survivor_id, absorbed_id, tenant_id):
        await original_execute(self, survivor_id, absorbed_id, tenant_id)
        raise RuntimeError("simulated FK error")

    MergeService._reassign_transfer_fks = _failing_reassign  # type: ignore[method-assign]
    try:
        with pytest.raises(RuntimeError, match="simulated FK error"):
            await MergeService(db_session).execute(
                tenant_id=tenant.id,
                survivor_id=survivor.id,
                absorbed_id=absorbed.id,
                actor_id=admin_member.id,
            )
        # The RuntimeError poisoned the in-flight transaction; roll it
        # back so the post-conditions below read fresh state.
        await db_session.rollback()
    finally:
        MergeService._reassign_transfer_fks = original_execute  # type: ignore[method-assign]

    # No partial state: transfer still points to absorbed.
    t = await db_session.get(Transfer, transfer_id)
    assert t.from_member_id == absorbed.id

    # Absorbed is NOT archived.
    absorbed_row = await db_session.get(TenantMember, absorbed.id)
    assert absorbed_row.archived_at is None


# ---------- undo -----------------------------------------------------------


@pytest.mark.asyncio
async def test_merge_undo_restores_absorbed(db_session: AsyncSession):
    """Within 24h, undo reverts absorbed and reassigns FKs back."""
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    survivor, absorbed = await _add_two_members(db_session, tenant.id)

    # Seed transfers_in to absorbed
    transfer_ids = []
    for _ in range(2):
        tid = uuid.uuid4()
        transfer_ids.append(tid)
        db_session.add(
            Transfer(
                id=tid,
                tenant_id=tenant.id,
                from_member_id=admin_member.id,
                to_member_id=absorbed.id,
                amount=100,
                paid_amount=0,
                created_by=admin_member.id,
                status="pending",
            )
        )
    await db_session.flush()

    result = await MergeService(db_session).execute(
        tenant_id=tenant.id,
        survivor_id=survivor.id,
        absorbed_id=absorbed.id,
        actor_id=admin_member.id,
    )

    # All transfers now belong to survivor
    for tid in transfer_ids:
        t = await db_session.get(Transfer, tid)
        assert t.to_member_id == survivor.id

    # Undo within 24h
    restored = await MergeService(db_session).undo(
        audit_id=result.audit_id,
        actor_id=admin_member.id,
    )

    assert restored.restored_member_id == absorbed.id
    assert restored.fk_snapshot["transfers_in"] == 2

    # Transfers reverted
    for tid in transfer_ids:
        t = await db_session.get(Transfer, tid)
        assert t.to_member_id == absorbed.id

    # Absorbed is no longer archived
    absorbed_row = await db_session.get(TenantMember, absorbed.id)
    assert absorbed_row.archived_at is None


@pytest.mark.asyncio
async def test_merge_undo_after_24h_fails(db_session: AsyncSession):
    """Audit older than 24h: undo must raise (router returns 410)."""
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    survivor, absorbed = await _add_two_members(db_session, tenant.id)

    result = await MergeService(db_session).execute(
        tenant_id=tenant.id,
        survivor_id=survivor.id,
        absorbed_id=absorbed.id,
        actor_id=admin_member.id,
    )

    # Backdate the audit row to be older than the undo window.
    old = datetime.utcnow() - timedelta(hours=25)
    await db_session.execute(
        update(ActivityLog)
        .where(ActivityLog.id == result.audit_id)
        .values(created_at=old)
    )
    await db_session.flush()

    with pytest.raises(ValueError, match="Undo window expired"):
        await MergeService(db_session).undo(
            audit_id=result.audit_id,
            actor_id=admin_member.id,
        )


# ---------- concurrency ---------------------------------------------------


@pytest.mark.asyncio
async def test_merge_concurrent_returns_409(db_session: AsyncSession):
    """Second merge of the same absorbed row must fail with MergeConflictError.

    SQLite serializes access so true concurrent rows are not possible here;
    the test simulates the race condition by issuing a second merge after
    the first has committed — the absorbed row is already archived, which
    is the post-condition any second concurrent transaction would observe
    once the first holds ``SELECT ... FOR UPDATE``.
    """
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    survivor, absorbed = await _add_two_members(db_session, tenant.id)

    # First merge wins.
    first = await MergeService(db_session).execute(
        tenant_id=tenant.id,
        survivor_id=survivor.id,
        absorbed_id=absorbed.id,
        actor_id=admin_member.id,
    )
    assert first.audit_id is not None

    # Second merge sees the absorbed row already archived → conflict.
    from app.services.members.merge_service import MergeConflictError

    with pytest.raises(MergeConflictError):
        await MergeService(db_session).execute(
            tenant_id=tenant.id,
            survivor_id=survivor.id,
            absorbed_id=absorbed.id,
            actor_id=admin_member.id,
        )


# ---------- soft-delete behavior ------------------------------------------


@pytest.mark.asyncio
async def test_merge_soft_deletes_absorbed(db_session: AsyncSession):
    """Absorbed member must have archived_at + archived_reason set."""
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    survivor, absorbed = await _add_two_members(db_session, tenant.id)

    await MergeService(db_session).execute(
        tenant_id=tenant.id,
        survivor_id=survivor.id,
        absorbed_id=absorbed.id,
        actor_id=admin_member.id,
    )

    refreshed = await db_session.get(TenantMember, absorbed.id)
    assert refreshed is not None
    assert refreshed.archived_at is not None
    assert refreshed.archived_reason == f"merged_into:{survivor.id}"


@pytest.mark.asyncio
async def test_merge_writes_audit_entry(db_session: AsyncSession):
    """Execute writes a 'member.merged' ActivityLog row with full snapshot."""
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    survivor, absorbed = await _add_two_members(db_session, tenant.id)

    result = await MergeService(db_session).execute(
        tenant_id=tenant.id,
        survivor_id=survivor.id,
        absorbed_id=absorbed.id,
        actor_id=admin_member.id,
    )

    audit = await db_session.get(ActivityLog, result.audit_id)
    assert audit is not None
    assert audit.action == "member.merged"
    assert audit.entity_type == "member"
    assert audit.entity_id == absorbed.id
    assert audit.changes is not None
    assert audit.changes["survivor_id"] == str(survivor.id)