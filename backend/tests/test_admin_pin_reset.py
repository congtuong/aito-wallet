"""Admin-only ``POST /api/tenants/{tid}/members/{mid}/reset-pin`` endpoint.

Generates a fresh 6-digit PIN, bumps ``auth_version`` (so any
outstanding ghost JWT for the member is invalidated), and writes an
audit-log row. The plaintext PIN is returned **once** in the response
body so the admin can share it out-of-band.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from courtpay.auth.jwt import create_token
from courtpay.auth.password import hash_password, verify_password
from courtpay.models.activity_log import ActivityLog
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.shared.repository import SQLAlchemyRepository


def _make_admin(
    db_session,
    *,
    user_id: uuid.UUID | None = None,
    role: str = "admin",
) -> tuple[User, Tenant, TenantMember]:
    """Create a verified user, a tenant, and an admin/owner member row."""
    from courtpay.auth.password import hash_password as _hp

    user = User(
        id=user_id or uuid.uuid4(),
        name="Admin",
        email=f"admin-{uuid.uuid4().hex[:8]}@example.com",
        password_hash=_hp("SecurePass123!"),  # pragma: allowlist secret
        phone="+84901010101",
        email_verified_at=__import__("datetime").datetime.utcnow(),
    )
    db_session.add(user)
    tenant = Tenant(
        id=uuid.uuid4(),
        name="Reset Club",
        invite_code=uuid.uuid4().hex[:11],
        share_token=uuid.uuid4().hex,
    )
    db_session.add(tenant)
    admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user.id,
        name="Admin",
        role=role,
        phone="+84901010101",
    )
    db_session.add(admin)

    return user, tenant, admin


@pytest.mark.asyncio
async def test_admin_reset_pin_returns_plaintext_and_bumps_auth_version(
    db_session, async_client
):
    user, tenant, admin = _make_admin(db_session)

    target = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,  # ghost
        name="Target",
        role="guest",
        phone="+84912345000",
        pin_hash=hash_password("111111"),
        auth_version=2,
        pin_disabled_at=__import__("datetime").datetime.utcnow(),
    )
    db_session.add(target)
    await db_session.commit()

    from httpx import ASGITransport, AsyncClient
    from courtpay.main import app
    from courtpay.auth.jwt import create_token as _ct

    token = _ct(str(user.id))
    headers = {"Authorization": f"Bearer {token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as client:
        # Override get_db so the request uses our session.
        from courtpay.database import get_db as _gdb

        async def _override():
            yield db_session

        app.dependency_overrides[_gdb] = _override
        resp = await client.post(
            f"/api/tenants/{tenant.id}/members/{target.id}/reset-pin",
            headers=headers,
        )
    app.dependency_overrides.clear()

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["member_id"] == str(target.id)
    assert len(body["pin"]) == 6 and body["pin"].isdigit()

    # Re-fetch to confirm DB state.
    repo = SQLAlchemyRepository(TenantMember, db_session)
    fresh = await repo.get_by_id(target.id)
    assert fresh.auth_version == 3
    assert fresh.pin_disabled_at is None
    assert verify_password(body["pin"], fresh.pin_hash)


@pytest.mark.asyncio
async def test_admin_reset_pin_rejects_non_admin(db_session, async_client):
    """Regular-member caller must be denied (403)."""
    # Set up the admin so the tenant exists and the route can resolve
    # admins for permission checks, then a different user who is
    # a regular member of the same tenant.
    _admin_user, tenant, _ = _make_admin(db_session)

    regular_user = User(
        id=uuid.uuid4(),
        name="Regular",
        email=f"regular-{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("SecurePass123!"),  # pragma: allowlist secret
        phone="+84902020202",
    )
    db_session.add(regular_user)
    non_admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=regular_user.id,
        name="Regular",
        role="member",
    )
    db_session.add(non_admin)
    target = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Target",
        role="guest",
        pin_hash=hash_password("222222"),
    )
    db_session.add(target)
    await db_session.commit()

    from httpx import ASGITransport, AsyncClient
    from courtpay.main import app

    token = create_token(str(regular_user.id))
    headers = {"Authorization": f"Bearer {token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as client:
        from courtpay.database import get_db as _gdb

        async def _override():
            yield db_session

        app.dependency_overrides[_gdb] = _override
        resp = await client.post(
            f"/api/tenants/{tenant.id}/members/{target.id}/reset-pin",
            headers=headers,
        )
    app.dependency_overrides.clear()

    assert resp.status_code == 403, resp.text


@pytest.mark.asyncio
async def test_admin_reset_pin_cross_tenant_returns_404(db_session, async_client):
    user, tenant, _ = _make_admin(db_session)

    other_tenant = Tenant(
        id=uuid.uuid4(),
        name="Other",
        invite_code=uuid.uuid4().hex[:11],
        share_token=uuid.uuid4().hex,
    )
    db_session.add(other_tenant)
    target = TenantMember(
        id=uuid.uuid4(),
        tenant_id=other_tenant.id,  # belongs to a different tenant
        user_id=None,
        name="Foreign",
        role="guest",
        pin_hash=hash_password("333333"),
    )
    db_session.add(target)
    await db_session.commit()

    from httpx import ASGITransport, AsyncClient
    from courtpay.main import app
    from courtpay.auth.jwt import create_token as _ct

    token = _ct(str(user.id))
    headers = {"Authorization": f"Bearer {token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as client:
        from courtpay.database import get_db as _gdb

        async def _override():
            yield db_session

        app.dependency_overrides[_gdb] = _override
        resp = await client.post(
            f"/api/tenants/{tenant.id}/members/{target.id}/reset-pin",
            headers=headers,
        )
    app.dependency_overrides.clear()

    assert resp.status_code == 404, resp.text


@pytest.mark.asyncio
async def test_admin_reset_pin_writes_audit_row(db_session, async_client):
    user, tenant, _ = _make_admin(db_session)

    target = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Audited",
        role="guest",
        pin_hash=hash_password("444444"),
        auth_version=0,
    )
    db_session.add(target)
    await db_session.commit()

    from httpx import ASGITransport, AsyncClient
    from courtpay.main import app
    from courtpay.auth.jwt import create_token as _ct

    token = _ct(str(user.id))
    headers = {"Authorization": f"Bearer {token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as client:
        from courtpay.database import get_db as _gdb

        async def _override():
            yield db_session

        app.dependency_overrides[_gdb] = _override
        resp = await client.post(
            f"/api/tenants/{tenant.id}/members/{target.id}/reset-pin",
            headers=headers,
        )
    app.dependency_overrides.clear()

    assert resp.status_code == 200, resp.text

    stmt = select(ActivityLog).where(
        ActivityLog.action == "pin_reset",
        ActivityLog.entity_id == target.id,
    )
    rows = list((await db_session.execute(stmt)).scalars().all())
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_admin_reset_pin_invalidates_outstanding_ghost_jwt(
    db_session, async_client
):
    """A ghost JWT minted pre-reset must be rejected post-reset."""
    user, tenant, _ = _make_admin(db_session)

    target = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Stale",
        role="guest",
        pin_hash=hash_password("555555"),
        auth_version=0,
    )
    db_session.add(target)
    await db_session.commit()
    await db_session.refresh(target)

    # Mint a ghost JWT at the OLD auth_version=0.
    stale = create_token(
        str(target.id),
        token_type="access",
        extra_payload={
            "tenant_id": str(tenant.id),
            "member_id": str(target.id),
            "member_auth_version": 0,
            "ghost": True,
        },
    )

    from httpx import ASGITransport, AsyncClient
    from courtpay.main import app
    from courtpay.auth.jwt import create_token as _ct

    token = _ct(str(user.id))
    headers = {"Authorization": f"Bearer {token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as client:
        from courtpay.database import get_db as _gdb

        async def _override():
            yield db_session

        app.dependency_overrides[_gdb] = _override
        resp = await client.post(
            f"/api/tenants/{tenant.id}/members/{target.id}/reset-pin",
            headers=headers,
        )
    app.dependency_overrides.clear()

    assert resp.status_code == 200, resp.text

    # Now the stale ghost JWT must be rejected.
    from courtpay.shared.dependencies import get_member_or_user
    from fastapi import HTTPException

    class _Creds:
        credentials = stale

    with pytest.raises(HTTPException) as exc:
        await get_member_or_user(
            tenant_id=tenant.id,
            credentials=_Creds(),
            db=db_session,
        )
    assert exc.value.status_code == 401
