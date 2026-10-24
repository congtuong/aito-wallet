"""Tests for server-side search + filters on the members list endpoint.

Ghost deprecation: the ``is_ghost`` filter is gone. This file exercises
the remaining filters (``q``, ``role``, ``archived``) and pagination.
The test data uses ``TenantService.join`` — the only path to a real
``TenantMember`` row post-deprecation.
"""
from __future__ import annotations

import time
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import create_token
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.members.service import MemberService
from courtpay.services.tenants.service import TenantService
from courtpay.shared.repository import SQLAlchemyRepository


def _admin_token(user_id: uuid.UUID) -> str:
    return create_token(str(user_id), token_type="access")


async def _seed_tenant_with_admin(
    db_session: AsyncSession,
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """Create tenant + admin user + admin member; return ids."""
    user = User(
        id=uuid.uuid4(),
        email=f"admin-{uuid.uuid4()}@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="Admin",
        phone="+84900000001",
    )
    db_session.add(user)
    await db_session.flush()

    tenant = await TenantService(db_session).create(user.id, "Search Club")

    repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await repo.get_all(tenant_id=tenant.id, user_id=user.id)
    admin_member = members[0]
    return tenant.id, admin_member.id, user.id


async def _join_member(
    db_session: AsyncSession, tenant_id: uuid.UUID, name: str, phone: str
) -> User:
    """Create a User row and join the tenant. Returns the User."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email=f"join-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name=name,
    )
    user.phone = phone
    await db_session.flush()
    await TenantService(db_session).join(user.id, (await _get_invite_code(db_session, tenant_id)))
    return user


async def _get_invite_code(db_session: AsyncSession, tenant_id: uuid.UUID) -> str:
    from courtpay.models.tenant import Tenant as TenantModel
    from courtpay.shared.repository import SQLAlchemyRepository as Repo

    t = await Repo(TenantModel, db_session).get_by_id(tenant_id)
    return t.invite_code


@pytest.mark.asyncio
async def test_list_filters_by_name(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant_id, _, admin_user_id = await _seed_tenant_with_admin(db_session)

    await _join_member(db_session, tenant_id, "Alice Foo", "+84901111000")
    await _join_member(db_session, tenant_id, "Bob Bar", "+84902222000")
    await _join_member(db_session, tenant_id, "Charlie", "+84903333000")

    headers = {"Authorization": f"Bearer {_admin_token(admin_user_id)}"}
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

    await _join_member(db_session, tenant_id, "Alice", "+84912223344")
    await _join_member(db_session, tenant_id, "Bob", "+84988776655")

    headers = {"Authorization": f"Bearer {_admin_token(admin_user_id)}"}
    response = await client.get(
        f"/api/tenants/{tenant_id}/members?q=91222",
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

    await _join_member(db_session, tenant_id, "One", "+84901111000")
    await _join_member(db_session, tenant_id, "Two", "+84901111001")
    # Promote "Two" to admin to exercise the role filter.
    from courtpay.models.tenant_member import TenantMember as TM
    from sqlalchemy import select, update

    await db_session.execute(
        update(TM)
        .where(TM.tenant_id == tenant_id, TM.name == "Two")
        .values(role="admin")
    )
    await _join_member(db_session, tenant_id, "Three", "+84901111002")

    headers = {"Authorization": f"Bearer {_admin_token(admin_user_id)}"}
    response = await client.get(
        f"/api/tenants/{tenant_id}/members?role=admin",
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Two" in names


@pytest.mark.asyncio
async def test_list_filters_by_archived(
    client: AsyncClient,
    db_session: AsyncSession,
):
    tenant_id, admin_member_id, admin_user_id = await _seed_tenant_with_admin(db_session)

    target_user = await _join_member(
        db_session, tenant_id, "To Archive", "+84901111005"
    )
    target = (
        await SQLAlchemyRepository(TenantMember, db_session).get_all(
            tenant_id=tenant_id, user_id=target_user.id
        )
    )[0]
    await _join_member(db_session, tenant_id, "Active One", "+84901111006")
    await _join_member(db_session, tenant_id, "Active Two", "+84901111007")

    service = MemberService(db_session)
    await service.remove(
        tenant_id=tenant_id,
        member_id=target.id,
        actor_id=admin_member_id,
        reason="user_requested",
    )

    headers = {"Authorization": f"Bearer {_admin_token(admin_user_id)}"}

    default_resp = await client.get(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
    )
    assert default_resp.status_code == 200
    default_ids = {item["id"] for item in default_resp.json()["items"]}
    assert str(target.id) not in default_ids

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

    for i in range(25):
        await _join_member(db_session, tenant_id, f"M{i:02d}", f"+84912{i:06d}")

    headers = {"Authorization": f"Bearer {_admin_token(admin_user_id)}"}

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

    ids1 = {item["id"] for item in body1["items"]}
    ids2 = {item["id"] for item in body2["items"]}
    assert ids1.isdisjoint(ids2)


@pytest.mark.asyncio
async def test_list_performance_5k(
    db_session: AsyncSession,
):
    """Seed 5000 members, run a role-filter query via service.list and
    assert it returns within 5s on SQLite (the SLA is <300ms on Postgres
    with the right index)."""
    tenant_id, _, _ = await _seed_tenant_with_admin(db_session)

    # Bulk-insert via ORM. The conftest's ``before_insert`` shim fills
    # ``user_id`` with a random UUID so the NOT NULL constraint is
    # satisfied without a real User row.
    members = [
        TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            name=f"Member {i:05d}",
            phone=f"+8491{i:07d}",
            balance=0,
            role="member",
        )
        for i in range(5000)
    ]
    db_session.add_all(members)
    await db_session.flush()

    service = MemberService(db_session)
    start = time.perf_counter()
    items, total = await service.list(
        tenant_id, page=1, page_size=20, role="member"
    )
    elapsed = time.perf_counter() - start

    assert total >= 5000
    assert len(items) == 20
    assert elapsed < 5.0, f"query took {elapsed:.2f}s"
