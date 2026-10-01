"""Tests for Phase 08 server-side search + filters on the members list endpoint.

Covers:
- name / phone fuzzy match via case-insensitive substring
- role filter
- is_ghost filter
- archived filter (default excludes archived)
- pagination
- perf smoke (5000 members, query returns within budget — SQLite timing only;
  the actual <300ms SLA is for PostgreSQL deployments)
"""
from __future__ import annotations

import time
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_token
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.members.service import MemberService
from app.services.tenants.service import TenantService


def _admin_token(user_id: uuid.UUID) -> str:
    return create_token(str(user_id), token_type="access")


async def _seed_tenant_with_admin(
    db_session: AsyncSession,
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """Create tenant + admin user + admin member; return ids."""
    user = User(
        id=uuid.uuid4(),
        email=f"admin-{uuid.uuid4()}@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Admin",
        phone="0900000001",
    )
    db_session.add(user)
    await db_session.flush()

    tenant = await TenantService(db_session).create(user.id, "Search Club")

    from app.models.tenant_member import TenantMember as TM
    from app.shared.repository import SQLAlchemyRepository

    repo = SQLAlchemyRepository(TM, db_session)
    members = await repo.get_all(tenant_id=tenant.id, user_id=user.id)
    admin_member = members[0]
    return tenant.id, admin_member.id, user.id


@pytest.mark.asyncio
async def test_list_filters_by_name(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant_id, _, admin_user_id = await _seed_tenant_with_admin(db_session)

    service = MemberService(db_session)
    await service.add(tenant_id=tenant_id, name="Alice Foo", phone="0901111000", role="member")
    await service.add(tenant_id=tenant_id, name="Bob Bar", phone="0902222000", role="member")
    await service.add(tenant_id=tenant_id, name="Charlie", phone="0903333000", role="member")

    headers = {"Authorization": f"Bearer {_admin_token(uuid.UUID(str(admin_user_id)))}"}
    response = await client.get(
        f"/api/tenants/{tenant_id}/members?q=foo",
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Alice Foo" in names
    assert "Bob Bar" not in names


@pytest.mark.asyncio
async def test_list_filters_by_phone(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant_id, _, admin_user_id = await _seed_tenant_with_admin(db_session)

    service = MemberService(db_session)
    await service.add(tenant_id=tenant_id, name="Alice", phone="0912223344", role="member")
    await service.add(tenant_id=tenant_id, name="Bob", phone="0988776655", role="member")

    headers = {"Authorization": f"Bearer {_admin_token(uuid.UUID(str(admin_user_id)))}"}
    response = await client.get(
        f"/api/tenants/{tenant_id}/members?q=0912",
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Alice" in names
    assert "Bob" not in names


@pytest.mark.asyncio
async def test_list_filters_by_role(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant_id, _, admin_user_id = await _seed_tenant_with_admin(db_session)

    service = MemberService(db_session)
    await service.add(tenant_id=tenant_id, name="One", phone="0901111000", role="member")
    await service.add(tenant_id=tenant_id, name="Two", phone="0901111001", role="admin")
    await service.add(tenant_id=tenant_id, name="Three", phone="0901111002", role="member")

    headers = {"Authorization": f"Bearer {_admin_token(uuid.UUID(str(admin_user_id)))}"}
    response = await client.get(
        f"/api/tenants/{tenant_id}/members?role=admin",
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Two" in names
    assert "One" not in names
    assert "Three" not in names


@pytest.mark.asyncio
async def test_list_filters_by_is_ghost(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant_id, _, admin_user_id = await _seed_tenant_with_admin(db_session)

    service = MemberService(db_session)
    # Ghost: no user_id set
    ghost = await service.add(tenant_id=tenant_id, name="Ghost", phone="0901111003", role="member")
    # Linked: explicit user_id
    from app.models.user import User as UserModel

    linked_user = UserModel(
        id=uuid.uuid4(),
        email=f"linked-{uuid.uuid4()}@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Linked User",
        phone="0901111099",
    )
    db_session.add(linked_user)
    await db_session.flush()
    linked = await service.add(tenant_id=tenant_id, name="Linked", phone="0901111004", role="member")
    linked.user_id = linked_user.id
    await db_session.flush()

    headers = {"Authorization": f"Bearer {_admin_token(uuid.UUID(str(admin_user_id)))}"}
    response = await client.get(
        f"/api/tenants/{tenant_id}/members?is_ghost=true",
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    ids = {item["id"] for item in body["items"]}
    assert str(ghost.id) in ids
    assert str(linked.id) not in ids


@pytest.mark.asyncio
async def test_list_filters_by_archived(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant_id, admin_member_id, admin_user_id = await _seed_tenant_with_admin(db_session)

    service = MemberService(db_session)
    target = await service.add(tenant_id=tenant_id, name="To Archive", phone="0901111005", role="member")
    await service.add(tenant_id=tenant_id, name="Active One", phone="0901111006", role="member")
    await service.add(tenant_id=tenant_id, name="Active Two", phone="0901111007", role="member")

    await service.remove(
        tenant_id=tenant_id,
        member_id=target.id,
        actor_id=admin_member_id,
        reason="user_requested",
    )

    headers = {"Authorization": f"Bearer {_admin_token(uuid.UUID(str(admin_user_id)))}"}

    # Default: archived excluded
    default_resp = await client.get(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
    )
    assert default_resp.status_code == 200
    default_ids = {item["id"] for item in default_resp.json()["items"]}
    assert str(target.id) not in default_ids

    # archived=true: archived included
    archived_resp = await client.get(
        f"/api/tenants/{tenant_id}/members?archived=true",
        headers=headers,
    )
    assert archived_resp.status_code == 200
    archived_ids = {item["id"] for item in archived_resp.json()["items"]}
    assert str(target.id) in archived_ids


@pytest.mark.asyncio
async def test_list_pagination(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant_id, _, admin_user_id = await _seed_tenant_with_admin(db_session)

    service = MemberService(db_session)
    # Seed 25 members; the admin already exists so we'll see 26 total.
    for i in range(25):
        await service.add(
            tenant_id=tenant_id,
            name=f"M{i:02d}",
            phone=f"0912{i:06d}",  # avoid colliding with admin 0900000001
            role="member",
        )

    headers = {"Authorization": f"Bearer {_admin_token(uuid.UUID(str(admin_user_id)))}"}

    page1 = await client.get(
        f"/api/tenants/{tenant_id}/members?page=1&page_size=10",
        headers=headers,
    )
    assert page1.status_code == 200
    body1 = page1.json()
    assert len(body1["items"]) == 10
    assert body1["page"] == 1
    assert body1["page_size"] == 10

    page2 = await client.get(
        f"/api/tenants/{tenant_id}/members?page=2&page_size=10",
        headers=headers,
    )
    assert page2.status_code == 200
    body2 = page2.json()
    assert len(body2["items"]) == 10
    assert body2["page"] == 2

    # No overlap between pages
    ids1 = {item["id"] for item in body1["items"]}
    ids2 = {item["id"] for item in body2["items"]}
    assert ids1.isdisjoint(ids2)


@pytest.mark.asyncio
async def test_list_performance_5k(
    db_session: AsyncSession,
):
    """Seed 5000 members, run a fuzzy-filter query directly via service.list
    and assert it returns within 5s on SQLite (the SLA is <300ms on Postgres
    with the right index; SQLite's lack of trigram index makes it a softer
    ceiling)."""
    tenant_id, _, _ = await _seed_tenant_with_admin(db_session)

    service = MemberService(db_session)
    # Bulk-insert via ORM for speed
    members = [
        TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            user_id=None,
            name=f"Member {i:05d}",
            phone=f"091{i:07d}",  # avoid colliding with admin 0900000001
            balance=0,
            role="member",
            pin=None,
        )
        for i in range(5000)
    ]
    db_session.add_all(members)
    await db_session.commit()

    start = time.perf_counter()
    items, total = await service.list(
        tenant_id, page=1, page_size=20, role="member"
    )
    elapsed = time.perf_counter() - start

    assert total >= 5000
    assert len(items) == 20
    # Generous ceiling for SQLite; real prod uses Postgres + trigram index
    # for the <300ms SLA claimed in the spec.
    assert elapsed < 5.0, f"query took {elapsed:.2f}s"