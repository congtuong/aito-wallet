"""Tests for settlement router — TDD RED→GREEN→REFACTOR.

Covers:
- GET /settlements/simplified
- POST /settlements/bulk-create (self + tenant scope + auth)
"""

import uuid
from datetime import datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.models.user import User


# --- Helpers ---


async def _create_user(db: AsyncSession, email: str, name: str) -> User:
    user = User(
        id=uuid.uuid4(),
        name=name,
        email=email,
        password_hash="hashed", # pragma: allowlist secret
    )
    db.add(user)
    await db.flush()
    return user


async def _create_tenant_and_member(
    db: AsyncSession,
    user: User,
    role: str = "member",
) -> tuple[Tenant, TenantMember]:
    tenant = Tenant(id=uuid.uuid4(), name="Test", invite_code=str(uuid.uuid4())[:8])
    db.add(tenant)
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user.id,
        name=user.name,
        role=role,
    )
    db.add(member)
    await db.flush()
    return tenant, member


async def _create_pending_transfer(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    amount: int,
) -> Transfer:
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        amount=amount,
        description="test",
        created_by=from_member_id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db.add(transfer)
    await db.flush()
    return transfer


def _token_for(user: User) -> str:
    from app.auth.jwt import create_token

    return create_token(str(user.id))


def _auth_headers(user: User) -> dict:
    return {"Authorization": f"Bearer {_token_for(user)}"}


# --- GET /settlements/simplified ---


@pytest.mark.asyncio
async def test_get_simplified_debts(async_client: AsyncClient, db_session: AsyncSession):
    """Should return pairwise net debts for the tenant."""
    user = await _create_user(db_session, "a@example.com", "Alice")
    tenant, member_a = await _create_tenant_and_member(db_session, user, role="admin")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", role="member"
    )
    member_c = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Charlie", role="member"
    )
    db_session.add_all([member_b, member_c])
    await db_session.flush()

    # A->B 50k, B->A 30k, B->C 20k
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_a.id, 30_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_c.id, 20_000)
    await db_session.commit()

    response = await async_client.get(
        f"/api/tenants/{tenant.id}/settlements/simplified",
        headers=_auth_headers(user),
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    amounts = {(d["from_member_id"], d["to_member_id"]): d["net_amount"] for d in data}
    assert amounts[(str(member_a.id), str(member_b.id))] == 20_000
    assert amounts[(str(member_b.id), str(member_c.id))] == 20_000


@pytest.mark.asyncio
async def test_get_simplified_debts_empty(async_client: AsyncClient, db_session: AsyncSession):
    """Should return empty list when no pending debts."""
    user = await _create_user(db_session, "b@example.com", "Bob")
    tenant, _ = await _create_tenant_and_member(db_session, user, role="admin")
    await db_session.commit()

    response = await async_client.get(
        f"/api/tenants/{tenant.id}/settlements/simplified",
        headers=_auth_headers(user),
    )

    assert response.status_code == 200
    assert response.json() == []


# --- POST /settlements/bulk-create ---


@pytest.mark.asyncio
async def test_bulk_create_self_scope(async_client: AsyncClient, db_session: AsyncSession):
    """Self scope: only create batches where current member is debtor."""
    user_a = await _create_user(db_session, "a2@example.com", "Alice")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", role="member"
    )
    member_c = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Charlie", role="member"
    )
    db_session.add_all([member_b, member_c])
    await db_session.flush()

    # A->B 50k, B->A 30k, B->C 20k
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_a.id, 30_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_c.id, 20_000)
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/bulk-create",
        headers=_auth_headers(user_a),
        json={"scope": "self"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["batch"]["from_member_id"] == str(member_a.id)
    assert data[0]["batch"]["to_member_id"] == str(member_b.id)
    assert data[0]["batch"]["total_amount"] == 20_000


@pytest.mark.asyncio
async def test_bulk_create_tenant_scope_admin(async_client: AsyncClient, db_session: AsyncSession):
    """Tenant scope as admin: create all net settlement batches."""
    user_a = await _create_user(db_session, "admin@example.com", "Admin")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="admin")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", role="member"
    )
    member_c = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Charlie", role="member"
    )
    db_session.add_all([member_b, member_c])
    await db_session.flush()

    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_a.id, 30_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_c.id, 20_000)
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/bulk-create",
        headers=_auth_headers(user_a),
        json={"scope": "tenant"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2


@pytest.mark.asyncio
async def test_bulk_create_tenant_scope_forbidden(async_client: AsyncClient, db_session: AsyncSession):
    """Tenant scope as non-admin should return 403."""
    user_a = await _create_user(db_session, "member@example.com", "Member")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/bulk-create",
        headers=_auth_headers(user_a),
        json={"scope": "tenant"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_bulk_create_invalid_scope(async_client: AsyncClient, db_session: AsyncSession):
    """Invalid scope should return 400."""
    user = await _create_user(db_session, "u@example.com", "User")
    tenant, _ = await _create_tenant_and_member(db_session, user, role="admin")
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/bulk-create",
        headers=_auth_headers(user),
        json={"scope": "invalid"},
    )

    assert response.status_code == 400
