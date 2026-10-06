"""Atomic register+join: one POST creates the User and the TenantMember
inside a single transaction. The share-token-gated join collapses into
register so the frontend never has to do register-then-join."""

import uuid
from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.tenants.service import TenantService
from app.shared.repository import SQLAlchemyRepository


async def _setup_tenant_with_owner(db_session: AsyncSession) -> tuple[Tenant, User]:
    """Create an owner user + tenant with a known share_token."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner-atomic@example.com",  # pragma: allowlist secret
        password_hash="hash",
        name="Atomic Owner",
    )
    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "Atomic Club")
    share_token = str(uuid.uuid4())
    tenant.share_token = share_token
    await db_session.flush()
    return tenant, owner


@pytest.mark.asyncio
async def test_register_with_share_token_creates_user_and_member_atomically(
    db_session: AsyncSession,
):
    """POST /api/auth/register with share_token+tenant_id creates both rows."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    from app.database import get_db
    from app.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/auth/register",
            json={
                "email": "fresh-atomic@example.com",  # pragma: allowlist secret
                "password": "goodpass123",  # pragma: allowlist secret
                "name": "Fresh User",
                "share_token": tenant.share_token,
                "tenant_id": str(tenant.id),
            },
        )

    assert response.status_code == 200, response.text
    data = response.json()
    assert "access_token" in data
    assert data.get("tenant_id") == str(tenant.id)
    assert data.get("member_id") is not None

    # Verify the user was created.
    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="fresh-atomic@example.com")
    assert len(users) == 1
    new_user = users[0]

    # Verify the membership was created.
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await member_repo.get_all(tenant_id=tenant.id, user_id=new_user.id)
    assert len(members) == 1
    assert members[0].role == "member"

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_register_with_share_token_pin_required_returns_400(
    db_session: AsyncSession,
):
    """PIN-required tenant without pin → 400 with `pin_required` discriminator."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    from app.auth.password import hash_password

    tenant.invite_pin = hash_password("123456")
    await db_session.flush()

    from app.database import get_db
    from app.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/auth/register",
            json={
                "email": "pin-missing@example.com",  # pragma: allowlist secret
                "password": "goodpass123",  # pragma: allowlist secret
                "name": "Pin Missing",
                "share_token": tenant.share_token,
                "tenant_id": str(tenant.id),
            },
        )

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "pin_required"

    # No orphan user — transaction rolled back.
    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="pin-missing@example.com")
    assert len(users) == 0

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_register_with_share_token_and_pin_succeeds(
    db_session: AsyncSession,
):
    """Retry with PIN → both user and member created."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    from app.auth.password import hash_password

    tenant.invite_pin = hash_password("123456")
    await db_session.flush()

    from app.database import get_db
    from app.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/auth/register",
            json={
                "email": "pin-retry@example.com",  # pragma: allowlist secret
                "password": "goodpass123",  # pragma: allowlist secret
                "name": "Pin Retry",
                "share_token": tenant.share_token,
                "tenant_id": str(tenant.id),
                "pin": "123456",
            },
        )

    assert response.status_code == 200, response.text

    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="pin-retry@example.com")
    assert len(users) == 1
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await member_repo.get_all(tenant_id=tenant.id, user_id=users[0].id)
    assert len(members) == 1

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_register_with_mismatched_share_token_returns_401(
    db_session: AsyncSession,
):
    """Wrong share_token → 401, no orphan user."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    from app.database import get_db
    from app.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/auth/register",
            json={
                "email": "bad-token@example.com",  # pragma: allowlist secret
                "password": "goodpass123",  # pragma: allowlist secret
                "name": "Bad Token",
                "share_token": str(uuid.uuid4()),
                "tenant_id": str(tenant.id),
            },
        )

    assert response.status_code == 401, response.text

    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="bad-token@example.com")
    assert len(users) == 0

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_register_without_share_context_creates_user_only(
    db_session: AsyncSession,
):
    """Direct signup (no share_token) → user only, no tenant_id/member_id in response."""
    from app.database import get_db
    from app.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/auth/register",
            json={
                "email": "direct-signup@example.com",  # pragma: allowlist secret
                "password": "goodpass123",  # pragma: allowlist secret
                "name": "Direct",
            },
        )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data.get("tenant_id") is None
    assert data.get("member_id") is None

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_register_join_failure_rolls_back_user(
    db_session: AsyncSession,
):
    """If join fails after user creation (e.g., wrong PIN), the user creation
    must roll back too — no orphan user remains. We simulate by passing a
    mismatched PIN: the user must NOT exist after the 400."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    from app.auth.password import hash_password

    tenant.invite_pin = hash_password("123456")
    await db_session.flush()

    from app.database import get_db
    from app.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/auth/register",
            json={
                "email": "wrong-pin@example.com",  # pragma: allowlist secret
                "password": "goodpass123",  # pragma: allowlist secret
                "name": "Wrong Pin",
                "share_token": tenant.share_token,
                "tenant_id": str(tenant.id),
                "pin": "000000",
            },
        )

    assert response.status_code == 400, response.text

    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="wrong-pin@example.com")
    assert len(users) == 0, "user must be rolled back on join failure"

    app.dependency_overrides.clear()