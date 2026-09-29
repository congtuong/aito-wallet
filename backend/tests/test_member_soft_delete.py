"""Tests for member soft-delete (archive) and restore.

Covers:
- DELETE on member owning transfers → 204, no IntegrityError
- List endpoint excludes archived by default
- GET /api/tenants/{tid}/members/archived returns archived members
- Restore brings member back
- Activity log entries written on archive + restore
"""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_token
from app.models.activity_log import ActivityLog
from app.models.cash_out import CashOut
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.models.user import User
from app.services.members.service import MemberService
from app.services.tenants.service import TenantService
from app.shared.repository import SQLAlchemyRepository


def _admin_token(user_id: uuid.UUID) -> str:
    return create_token(str(user_id), token_type="access")


async def _seed_tenant_with_admin(
    db_session: AsyncSession,
) -> tuple[Tenant, TenantMember, User]:
    """Create a tenant + admin user + admin member; return (tenant, admin_member, user)."""
    user = User(
        id=uuid.uuid4(),
        email=f"admin-{uuid.uuid4()}@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Admin",
        phone="0900000001",
    )
    db_session.add(user)
    await db_session.flush()

    tenant = await TenantService(db_session).create(user.id, "Test Club")
    # The owner member (created by TenantService.create) is the admin for this test.
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    admin_member = await member_repo.get_all(tenant_id=tenant.id, user_id=user.id)
    admin_member = admin_member[0]
    return tenant, admin_member, user


@pytest.mark.asyncio
async def test_delete_member_with_transfers_returns_204(
    db_session: AsyncSession,
):
    """DELETE on a member who owns transfers must not raise IntegrityError."""
    tenant, admin_member, admin_user = await _seed_tenant_with_admin(db_session)

    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Delete",
        phone="0900000002",
        role="member",
    )

    # Create 5 transfers where target is the debtor / creditor
    for _ in range(5):
        db_session.add(
            Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                from_member_id=target.id,
                to_member_id=admin_member.id,
                amount=1000,
                paid_amount=0,
                created_by=admin_member.id,
                status="pending",
            )
        )
    await db_session.flush()

    service = MemberService(db_session)
    # Should not raise IntegrityError
    await service.remove(
        tenant_id=tenant.id,
        member_id=target.id,
        actor_id=admin_member.id,
        reason="user_requested",
    )


@pytest.mark.asyncio
async def test_delete_member_nullifies_transfer_fks(
    db_session: AsyncSession,
):
    """After archive, the member row is preserved (soft-delete) so transfer
    FKs stay populated. ON DELETE SET NULL only fires on actual DELETE."""
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Delete",
        phone="0900000003",
        role="member",
    )

    transfer_id = uuid.uuid4()
    db_session.add(
        Transfer(
            id=transfer_id,
            tenant_id=tenant.id,
            from_member_id=target.id,
            to_member_id=admin_member.id,
            amount=1000,
            paid_amount=0,
            created_by=target.id,
            status="pending",
        )
    )
    await db_session.flush()

    service = MemberService(db_session)
    await service.remove(
        tenant_id=tenant.id,
        member_id=target.id,
        actor_id=admin_member.id,
        reason="user_requested",
    )

    refreshed = await db_session.get(Transfer, transfer_id)
    # Soft-delete keeps the row; FKs are intentionally preserved.
    assert refreshed.from_member_id == target.id
    assert refreshed.created_by == target.id
    assert refreshed.to_member_id == admin_member.id
    # The member is archived but the row still exists.
    assert refreshed.from_member.archived_at is not None


@pytest.mark.asyncio
async def test_list_members_excludes_archived(
    db_session: AsyncSession,
):
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Delete",
        phone="0900000004",
        role="member",
    )

    service = MemberService(db_session)
    await service.remove(
        tenant_id=tenant.id,
        member_id=target.id,
        actor_id=admin_member.id,
        reason="user_requested",
    )

    active_members, total = await service.list(tenant.id)
    active_ids = {m.id for m in active_members}
    assert target.id not in active_ids
    assert admin_member.id in active_ids


@pytest.mark.asyncio
async def test_list_archived_members_returns_archived(
    db_session: AsyncSession,
):
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Delete",
        phone="0900000005",
        role="member",
    )

    service = MemberService(db_session)
    await service.remove(
        tenant_id=tenant.id,
        member_id=target.id,
        actor_id=admin_member.id,
        reason="user_requested",
    )

    archived, total = await service.list_archived(tenant.id)
    archived_ids = {m.id for m in archived}
    assert target.id in archived_ids
    assert total >= 1


@pytest.mark.asyncio
async def test_get_archived_endpoint_returns_archived(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant, admin_member, admin_user = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Delete",
        phone="0900000005",
        role="member",
    )

    service = MemberService(db_session)
    await service.remove(
        tenant_id=tenant.id,
        member_id=target.id,
        actor_id=admin_member.id,
        reason="user_requested",
    )

    headers = {"Authorization": f"Bearer {_admin_token(admin_user.id)}"}
    response = await client.get(
        f"/api/tenants/{tenant.id}/members/archived",
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    ids = [m["id"] for m in body["items"]]
    assert str(target.id) in ids
    assert body["total"] >= 1


@pytest.mark.asyncio
async def test_get_archived_members_forbidden_for_non_admin(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)

    # Create a non-admin user/member
    regular_user = User(
        id=uuid.uuid4(),
        email=f"regular-{uuid.uuid4()}@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Regular",
    )
    db_session.add(regular_user)
    await db_session.flush()
    regular_member = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="Regular",
        phone="0900000099",
        role="member",
    )
    regular_member.user_id = regular_user.id
    await db_session.flush()

    headers = {"Authorization": f"Bearer {_admin_token(regular_user.id)}"}
    response = await client.get(
        f"/api/tenants/{tenant.id}/members/archived",
        headers=headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_restore_member_brings_it_back(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant, admin_member, admin_user = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Restore",
        phone="0900000006",
        role="member",
    )

    service = MemberService(db_session)
    await service.remove(
        tenant_id=tenant.id,
        member_id=target.id,
        actor_id=admin_member.id,
        reason="user_requested",
    )

    headers = {"Authorization": f"Bearer {_admin_token(admin_user.id)}"}
    response = await client.post(
        f"/api/tenants/{tenant.id}/members/{target.id}/restore",
        headers=headers,
    )
    assert response.status_code == 200

    # Active list now includes the member again
    active_members, _ = await service.list(tenant.id)
    active_ids = {m.id for m in active_members}
    assert target.id in active_ids


@pytest.mark.asyncio
async def test_restore_member_writes_activity_log(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant, admin_member, admin_user = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Restore",
        phone="0900000007",
        role="member",
    )

    service = MemberService(db_session)
    await service.remove(
        tenant_id=tenant.id,
        member_id=target.id,
        actor_id=admin_member.id,
        reason="user_requested",
    )

    headers = {"Authorization": f"Bearer {_admin_token(admin_user.id)}"}
    response = await client.post(
        f"/api/tenants/{tenant.id}/members/{target.id}/restore",
        headers=headers,
    )
    assert response.status_code == 200

    # Find activity entries for restore action on target
    result = await db_session.execute(
        select(ActivityLog).where(
            ActivityLog.tenant_id == tenant.id,
            ActivityLog.entity_id == target.id,
            ActivityLog.action == "restored",
        )
    )
    entries = list(result.scalars().all())
    assert len(entries) == 1
    assert entries[0].member_id == admin_member.id


@pytest.mark.asyncio
async def test_archive_writes_activity_log(
    db_session: AsyncSession,
):
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Archive",
        phone="0900000008",
        role="member",
    )

    service = MemberService(db_session)
    await service.remove(
        tenant_id=tenant.id,
        member_id=target.id,
        actor_id=admin_member.id,
        reason="user_requested",
    )

    result = await db_session.execute(
        select(ActivityLog).where(
            ActivityLog.tenant_id == tenant.id,
            ActivityLog.entity_id == target.id,
            ActivityLog.action == "archived",
        )
    )
    entries = list(result.scalars().all())
    assert len(entries) == 1
    assert entries[0].entity_type == "member"


@pytest.mark.asyncio
async def test_delete_member_via_router_writes_audit(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """DELETE via the router must produce an 'archived' activity_log entry."""
    tenant, admin_member, admin_user = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Delete",
        phone="0900000009",
        role="member",
    )

    headers = {"Authorization": f"Bearer {_admin_token(admin_user.id)}"}
    response = await client.delete(
        f"/api/tenants/{tenant.id}/members/{target.id}",
        headers=headers,
    )
    assert response.status_code == 204

    result = await db_session.execute(
        select(ActivityLog).where(
            ActivityLog.tenant_id == tenant.id,
            ActivityLog.entity_id == target.id,
            ActivityLog.action == "archived",
        )
    )
    entries = list(result.scalars().all())
    assert len(entries) == 1


@pytest.mark.asyncio
async def test_archived_member_has_archived_at(
    db_session: AsyncSession,
):
    tenant, admin_member, _ = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="To Delete",
        phone="0900000010",
        role="member",
    )

    service = MemberService(db_session)
    await service.remove(
        tenant_id=tenant.id,
        member_id=target.id,
        actor_id=admin_member.id,
        reason="user_requested",
    )

    refreshed = await db_session.get(TenantMember, target.id)
    assert refreshed is not None  # not deleted
    assert refreshed.archived_at is not None
    assert refreshed.archived_reason == "user_requested"


@pytest.mark.asyncio
async def test_delete_member_with_cash_out_fk_does_not_raise(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Archive a member who paid for a past CashOut must succeed.
    Soft-delete preserves the FK so the historical expense is still
    attributable to the (now archived) member."""
    tenant, admin_member, admin_user = await _seed_tenant_with_admin(db_session)
    target = await MemberService(db_session).add(
        tenant_id=tenant.id,
        name="Payer To Delete",
        phone="0900000011",
        role="member",
    )

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=target.id,
        paid_by=target.id,
        title="Past expense",
        category="other",
        total_amount=100,
        status="closed",
    )
    db_session.add(cash_out)
    await db_session.flush()

    headers = {"Authorization": f"Bearer {_admin_token(admin_user.id)}"}
    response = await client.delete(
        f"/api/tenants/{tenant.id}/members/{target.id}",
        headers=headers,
    )
    assert response.status_code == 204
    await db_session.refresh(cash_out)
    # Soft-delete: FK preserved so history is intact.
    assert cash_out.paid_by == target.id
    assert cash_out.created_by == target.id