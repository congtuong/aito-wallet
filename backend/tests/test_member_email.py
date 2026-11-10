"""Phone OR email ghost identity.

A ghost may be created with a phone or an email (one is required), and a
joining account is matched by either key. Phone and email pointing at
different ghosts is ambiguous and must not silently hijack either row.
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
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.auth.ghost_login import GhostLoginService
from courtpay.services.cache.service import InMemoryCacheService
from courtpay.services.members.service import MemberService
from courtpay.services.tenants.service import (
    AmbiguousGhostMatchError,
    TenantService,
)
from courtpay.shared.dependencies import get_tenant_member


async def _tenant(db_session: AsyncSession) -> Tenant:
    tenant = Tenant(
        id=uuid.uuid4(),
        name="Email Club",
        invite_code=f"eml{uuid.uuid4().hex[:8]}",
        share_token=uuid.uuid4().hex,
    )
    db_session.add(tenant)
    await db_session.flush()
    return tenant


async def _admin(db_session: AsyncSession, tenant: Tenant) -> TenantMember:
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=uuid.uuid4(),
        name="Admin",
        role="admin",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()
    return member


async def _user(
    db_session: AsyncSession,
    email: str,
    *,
    phone: str | None = None,
    name: str = "User",
) -> User:
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash="hash",
        name=name,
        phone=phone,
    )
    db_session.add(user)
    await db_session.flush()
    return user


async def _ghost(
    db_session: AsyncSession,
    tenant: Tenant,
    *,
    name: str = "Ghost",
    phone: str | None = None,
    email: str | None = None,
) -> TenantMember:
    ghost = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name=name,
        phone=phone,
        email=email,
        role="member",
        balance=0,
        pin_hash=hash_password("123456"),
        auth_version=0,
    )
    db_session.add(ghost)
    await db_session.flush()
    return ghost


def _client(db_session: AsyncSession, member: TenantMember) -> AsyncClient:
    async def override_get_db():
        yield db_session

    async def override_get_tenant_member():
        return member

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.mark.asyncio
async def test_create_ghost_with_email_only_returns_pin(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    admin = await _admin(db_session, tenant)

    client = _client(db_session, admin)
    async with client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={"name": "Email Ghost", "email": "Ghost@Example.com"},
        )
    app.dependency_overrides.clear()

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ghost@example.com"  # canonical storage
    assert body["phone"] is None
    assert body["user_id"] is None
    assert body["pin"] is not None  # a ghost can still sign in


@pytest.mark.asyncio
async def test_create_ghost_requires_phone_or_email(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    admin = await _admin(db_session, tenant)

    client = _client(db_session, admin)
    async with client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={"name": "No Contact"},
        )
    app.dependency_overrides.clear()

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_ghost_rejects_duplicate_email(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    admin = await _admin(db_session, tenant)

    client = _client(db_session, admin)
    async with client:
        first = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={"name": "First", "email": "dup@example.com"},
        )
        second = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={"name": "Second", "email": "DUP@example.com"},
        )
    app.dependency_overrides.clear()

    assert first.status_code == 201
    assert second.status_code == 400
    assert "Email already registered" in second.json()["detail"]


@pytest.mark.asyncio
async def test_email_match_links_the_ghost_on_join(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    ghost = await _ghost(db_session, tenant, email="match@example.com")
    user = await _user(db_session, "match@example.com")

    member = await TenantService(db_session).join(
        user.id,
        share_token=tenant.share_token,
        tenant_id=tenant.id,
    )

    assert member.id == ghost.id
    assert member.user_id == user.id
    assert member.email == "match@example.com"
    assert member.phone is None

    rows = (
        await db_session.execute(
            select(TenantMember).where(
                TenantMember.tenant_id == tenant.id,
                TenantMember.archived_at.is_(None),
            )
        )
    ).scalars().all()
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_phone_and_email_on_different_ghosts_are_ambiguous(
    db_session: AsyncSession,
):
    tenant = await _tenant(db_session)
    phone_ghost = await _ghost(
        db_session, tenant, name="Phone Ghost", phone="+84911111111"
    )
    email_ghost = await _ghost(
        db_session, tenant, name="Email Ghost", email="b@example.com"
    )
    user = await _user(
        db_session, "b@example.com", phone="+84911111111"
    )

    with pytest.raises(AmbiguousGhostMatchError):
        await TenantService(db_session).join(
            user.id,
            share_token=tenant.share_token,
            tenant_id=tenant.id,
        )

    rows = (
        await db_session.execute(
            select(TenantMember).where(
                TenantMember.tenant_id == tenant.id,
                TenantMember.archived_at.is_(None),
            )
        )
    ).scalars().all()
    assert {row.id for row in rows} == {phone_ghost.id, email_ghost.id}
    assert all(row.user_id is None for row in rows)


@pytest.mark.asyncio
async def test_ghost_login_accepts_email(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    await _ghost(db_session, tenant, email="login@example.com")

    service = GhostLoginService(db_session, cache=InMemoryCacheService())
    result = await service.login(
        share_token=tenant.share_token,
        email="Login@Example.com",
        pin="123456",
        ip="1.2.3.4",
        user_agent="test",
    )

    assert result["access_token"]
    assert result["member_email"] == "login@example.com"


@pytest.mark.asyncio
async def test_merge_moves_the_email_to_the_survivor(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    source = await _ghost(
        db_session, tenant, name="Source", email="old@example.com"
    )
    target = await _ghost(db_session, tenant, name="Target")

    await MemberService(db_session).merge(
        tenant.id, source.id, target.id, actor_id=target.id
    )

    assert target.email == "old@example.com"
    assert source.email is None
    assert source.archived_reason == f"merged_into:{target.id}"

    audit = (
        await db_session.execute(
            select(ActivityLog).where(ActivityLog.action == "members_merged")
        )
    ).scalar_one()
    assert audit.changes["email_moved"] is True


@pytest.mark.asyncio
async def test_member_search_matches_email(db_session: AsyncSession):
    tenant = await _tenant(db_session)
    await _ghost(db_session, tenant, name="One", email="findme@example.com")
    await _ghost(db_session, tenant, name="Two", email="other@example.com")

    members, total = await MemberService(db_session).list(
        tenant.id, q="findme@example"
    )

    assert total == 1
    assert members[0].name == "One"
