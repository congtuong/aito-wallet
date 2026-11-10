"""Admin member merge: move history, archive the source, keep the survivor.

The merge is the manual repair for a ghost row the phone match missed
(phone optional / different / absent). These tests cover the destructive
edges: self-transfers, duplicate line shares, duplicate event votes, and
the account link moving to the surviving row.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.password import hash_password
from courtpay.database import get_db
from courtpay.main import app
from courtpay.models.activity_log import ActivityLog
from courtpay.models.agents import AgentSession
from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.models.cash_out_note import CashOutNote
from courtpay.models.event import Event, EventVote
from courtpay.models.notification import Notification
from courtpay.models.recurring_cash_out import RecurringCashOut
from courtpay.models.settlement import SettlementBatch, settlement_batch_transfers
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.services.members.service import MemberService
from courtpay.shared.dependencies import get_tenant_member


async def _tenant(db_session: AsyncSession, name: str = "Merge Club") -> Tenant:
    tenant = Tenant(
        id=uuid.uuid4(),
        name=name,
        invite_code=f"mrg{uuid.uuid4().hex[:8]}",
        share_token=uuid.uuid4().hex,
    )
    db_session.add(tenant)
    await db_session.flush()
    return tenant


async def _user(db_session: AsyncSession, name: str = "Owner") -> User:
    user = User(
        id=uuid.uuid4(),
        email=f"{uuid.uuid4().hex[:8]}@example.com",
        password_hash="hash",
        name=name,
    )
    db_session.add(user)
    await db_session.flush()
    return user


async def _member(
    db_session: AsyncSession,
    tenant: Tenant,
    name: str,
    *,
    phone: str | None = None,
    user_id: uuid.UUID | None = None,
    role: str = "member",
) -> TenantMember:
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user_id,
        name=name,
        phone=phone,
        role=role,
        balance=0,
        pin_hash=hash_password("123456") if user_id is None else None,
        auth_version=0,
    )
    db_session.add(member)
    await db_session.flush()
    return member


@pytest.mark.asyncio
async def test_merge_moves_history_and_handles_duplicate_edges(
    db_session: AsyncSession,
):
    """Ghost → linked survivor: all references move, collisions are resolved."""
    tenant = await _tenant(db_session)
    owner_user = await _user(db_session)
    target = await _member(
        db_session, tenant, "Owner", phone=None, user_id=owner_user.id, role="owner"
    )
    source = await _member(
        db_session, tenant, "Old Ghost", phone="+84922222222", role="member"
    )

    # A pending debt between the two rows becomes a self-transfer.
    self_transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        from_member_id=source.id,
        to_member_id=target.id,
        amount=50000,
        paid_amount=0,
        description="Court share",
        status="pending",
        settlement_method="manual",
        source="manual",
        created_by=source.id,
    )
    # A top-up to the ghost follows the person.
    topup = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        from_member_id=None,
        to_member_id=source.id,
        amount=20000,
        paid_amount=0,
        description="Top-up",
        status="completed",
        settlement_method="manual",
        source="manual",
        created_by=source.id,
    )
    db_session.add_all([self_transfer, topup])
    await db_session.flush()

    # Duplicate line shares: ghost + owner on the same line item.
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=source.id,
        paid_by=source.id,
        title="Court",
        category="booking",
        total_amount=100000,
        status="open",
    )
    db_session.add(cash_out)
    await db_session.flush()
    line = CashOutLineItem(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        description="Court",
        quantity=1,
        unit_price=100000,
        amount=100000,
        sort_order=0,
    )
    db_session.add(line)
    await db_session.flush()
    source_split = CashOutLineSplit(
        id=uuid.uuid4(),
        cash_out_line_item_id=line.id,
        member_id=source.id,
        share_amount=40000,
    )
    target_split = CashOutLineSplit(
        id=uuid.uuid4(),
        cash_out_line_item_id=line.id,
        member_id=target.id,
        share_amount=60000,
    )
    db_session.add_all([source_split, target_split])
    await db_session.flush()
    self_transfer.split_id = source_split.id

    # Duplicate + unique event votes.
    event = Event(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        title="Session",
        created_by_member_id=source.id,
        status="open",
    )
    other_event = Event(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        title="Other",
        created_by_member_id=target.id,
        status="open",
    )
    db_session.add_all([event, other_event])
    await db_session.flush()
    db_session.add_all(
        [
            EventVote(
                id=uuid.uuid4(),
                event_id=event.id,
                voter_member_id=source.id,
                voter_name_snapshot="Old Ghost",
                vote_kind="no",
            ),
            EventVote(
                id=uuid.uuid4(),
                event_id=event.id,
                voter_member_id=target.id,
                voter_name_snapshot="Owner",
                vote_kind="yes",
            ),
            EventVote(
                id=uuid.uuid4(),
                event_id=other_event.id,
                voter_member_id=source.id,
                voter_name_snapshot="Old Ghost",
                vote_kind="yes",
            ),
        ]
    )

    db_session.add_all(
        [
            Notification(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                member_id=source.id,
                title="Hello",
                message="Hi",
                type="info",
            ),
            CashOutNote(
                id=uuid.uuid4(),
                cash_out_id=cash_out.id,
                author_member_id=source.id,
                content="note",
            ),
            RecurringCashOut(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                created_by=source.id,
                paid_by=source.id,
                title="Weekly",
                total_amount=100000,
                category="booking",
                line_items="[]",
                cron_pattern="weekly:tue",
                next_run=None,
                is_active=True,
            ),
            AgentSession(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                member_id=source.id,
                channel="web",
                _messages="[]",
            ),
        ]
    )
    batch = SettlementBatch(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        from_member_id=source.id,
        to_member_id=target.id,
        total_amount=50000,
        transfer_count=1,
        status="pending",
        created_by=source.id,
    )
    db_session.add(batch)
    await db_session.flush()
    await db_session.execute(
        settlement_batch_transfers.insert().values(
            settlement_batch_id=batch.id,
            transfer_id=self_transfer.id,
        )
    )
    await db_session.flush()

    # Merge the ghost into the account row.
    merged = await MemberService(db_session).merge(
        tenant.id, source.id, target.id, actor_id=target.id
    )

    assert merged.id == target.id
    assert merged.user_id == owner_user.id
    assert merged.phone == "+84922222222"  # moved because the target had none
    assert merged.role == "owner"

    assert source.archived_at is not None
    assert source.archived_reason == f"merged_into:{target.id}"
    assert source.user_id is None
    assert source.pin_hash is None
    assert source.auth_version == 1

    # The pending inter-row debt is a self-transfer and is cancelled.
    await db_session.refresh(self_transfer)
    assert self_transfer.from_member_id == target.id
    assert self_transfer.to_member_id == target.id
    assert self_transfer.status == "cancelled"

    # The top-up follows the person.
    await db_session.refresh(topup)
    assert topup.to_member_id == target.id

    # Duplicate shares are summed, the source split is gone, and the
    # transfer that pointed at it now points at the survivor's split.
    await db_session.refresh(target_split)
    assert target_split.share_amount == 100000
    assert await db_session.get(CashOutLineSplit, source_split.id) is None
    await db_session.refresh(self_transfer)
    assert self_transfer.split_id == target_split.id

    # Duplicate event vote drops; the unique one moves to the survivor.
    votes = (
        await db_session.execute(
            select(EventVote)
            .where(EventVote.event_id == event.id)
            .order_by(EventVote.voter_member_id)
        )
    ).scalars().all()
    assert len(votes) == 1
    assert votes[0].voter_member_id == target.id
    moved_vote = (
        await db_session.execute(
            select(EventVote).where(EventVote.event_id == other_event.id)
        )
    ).scalar_one()
    assert moved_vote.voter_member_id == target.id
    assert moved_vote.voter_name_snapshot == "Owner"

    # Single-column references moved.
    notification = (await db_session.execute(select(Notification))).scalar_one()
    assert notification.member_id == target.id
    note = (await db_session.execute(select(CashOutNote))).scalar_one()
    assert note.author_member_id == target.id
    recurring = (await db_session.execute(select(RecurringCashOut))).scalar_one()
    assert recurring.created_by == target.id
    assert recurring.paid_by == target.id
    session = (await db_session.execute(select(AgentSession))).scalar_one()
    assert session.member_id == target.id
    cash_out = await db_session.get(CashOut, cash_out.id)
    assert cash_out.created_by == target.id
    assert cash_out.paid_by == target.id

    # A pending batch between the two rows is cancelled too.
    await db_session.refresh(batch)
    assert batch.from_member_id == target.id
    assert batch.to_member_id == target.id
    assert batch.status == "cancelled"

    # Audit row records the merge and its counts.
    audit = (
        await db_session.execute(
            select(ActivityLog).where(ActivityLog.action == "members_merged")
        )
    ).scalar_one()
    assert audit.entity_id == target.id
    assert audit.changes["source_member_id"] == str(source.id)
    assert audit.changes["transfers"]["self_cancelled"] == 1
    assert audit.changes["line_splits"]["merged"] == 1


@pytest.mark.asyncio
async def test_merge_moves_the_account_link_to_the_surviving_ghost(
    db_session: AsyncSession,
):
    """Source has the account, target is a ghost: the survivor gets the account."""
    tenant = await _tenant(db_session)
    user = await _user(db_session)
    source = await _member(
        db_session, tenant, "Account Row", user_id=user.id, role="owner"
    )
    target = await _member(db_session, tenant, "Ghost Row", role="member")

    await MemberService(db_session).merge(
        tenant.id, source.id, target.id, actor_id=target.id
    )

    assert target.user_id == user.id
    assert target.role == "owner"
    assert source.user_id is None
    assert source.archived_at is not None


@pytest.mark.asyncio
async def test_merge_rejects_two_different_accounts(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    source = await _member(
        db_session, tenant, "A", user_id=(await _user(db_session, "A")).id
    )
    target = await _member(
        db_session, tenant, "B", user_id=(await _user(db_session, "B")).id
    )

    with pytest.raises(ValueError, match="two different user accounts"):
        await MemberService(db_session).merge(
            tenant.id, source.id, target.id, actor_id=target.id
        )


@pytest.mark.asyncio
async def test_merge_rejects_self_archived_and_cross_tenant(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    source = await _member(db_session, tenant, "Source")
    target = await _member(db_session, tenant, "Target")
    service = MemberService(db_session)

    with pytest.raises(ValueError, match="itself"):
        await service.merge(tenant.id, source.id, source.id)

    from courtpay.shared.time import now_naive_utc

    source.archived_at = now_naive_utc()
    source.archived_reason = "other"
    await db_session.flush()
    with pytest.raises(ValueError, match="already archived"):
        await service.merge(tenant.id, source.id, target.id)

    other_tenant = await _tenant(db_session, "Other")
    outsider = await _member(db_session, other_tenant, "Outsider")
    with pytest.raises(ValueError, match="Target member not found"):
        await service.merge(tenant.id, target.id, outsider.id)


@pytest.mark.asyncio
async def test_restore_refuses_a_merged_source(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    source = await _member(db_session, tenant, "Source")
    target = await _member(db_session, tenant, "Target")
    service = MemberService(db_session)

    await service.merge(tenant.id, source.id, target.id)
    with pytest.raises(ValueError, match="merged into another member"):
        await service.restore(tenant.id, source.id)


def _client(db_session: AsyncSession, member: TenantMember) -> AsyncClient:
    async def override_get_db():
        yield db_session

    async def override_get_tenant_member():
        return member

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.mark.asyncio
async def test_merge_route_admin_only_and_returns_the_survivor(
    db_session: AsyncSession,
):
    tenant = await _tenant(db_session)
    admin = await _member(db_session, tenant, "Admin", role="admin")
    source = await _member(db_session, tenant, "Source")
    target = await _member(db_session, tenant, "Target")

    client = _client(db_session, admin)
    async with client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/members/{source.id}/merge",
            json={"target_member_id": str(target.id)},
        )
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["id"] == str(target.id)
    await db_session.refresh(source)
    assert source.archived_at is not None

    non_admin = await _member(db_session, tenant, "Member", role="member")
    source2 = await _member(db_session, tenant, "Source 2")
    client = _client(db_session, non_admin)
    async with client:
        forbidden = await client.post(
            f"/api/tenants/{tenant.id}/members/{source2.id}/merge",
            json={"target_member_id": str(target.id)},
        )
    app.dependency_overrides.clear()
    assert forbidden.status_code == 403
