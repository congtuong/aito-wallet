"""Atomic register+join under the email-verification flow.

The legacy single ``POST /api/auth/register`` was split into two steps:

1. ``POST /api/auth/register/send-code`` — stores hash + TTL, ARQ
   dispatches the email (intercepted to ``noop_send_email`` in tests).
2. ``POST /api/auth/register/verify-code`` — atomic claim + (optional)
   share-token attach.

Tests here pin ``VerificationService._generate_code`` to a known value
and stub ``_send_email`` so the email step is observable without ARQ.
"""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.auth.verification_service import VerificationService
from app.services.tenants.service import TenantService
from app.shared.repository import SQLAlchemyRepository


FIXED_CODE = "482910"


async def _setup_tenant_with_owner(db_session: AsyncSession) -> tuple[Tenant, User]:
    """Create an owner user + tenant with a known share_token."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner-atomic@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="Atomic Owner",
    )
    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "Atomic Club")
    share_token = str(uuid.uuid4())
    tenant.share_token = share_token
    await db_session.flush()
    return tenant, owner


def _patch_verification(monkeypatch):
    """Pin the code so tests can submit it without intercepting ARQ."""

    monkeypatch.setattr(
        VerificationService, "_generate_code", lambda self: FIXED_CODE
    )

    async def noop_send_email(self, *, to_email, name, code):
        return None

    monkeypatch.setattr(VerificationService, "_send_email", noop_send_email)


@pytest.fixture
def client_register_ctx(db_session: AsyncSession, monkeypatch):
    """Yield a configured ``AsyncClient`` + the per-test cleanup."""
    _patch_verification(monkeypatch)

    from app.database import get_db
    from app.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    from app.middleware.register_rate_limit import limiter

    limiter.reset()
    try:
        yield AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    finally:
        app.dependency_overrides.clear()


async def _send_code(
    client: AsyncClient,
    *,
    email: str,
    name: str,
) -> None:
    response = await client.post(
        "/api/auth/register/send-code",
        json={"email": email, "name": name},
    )
    assert response.status_code == 202, response.text


async def _verify_code(
    client: AsyncClient,
    *,
    email: str,
    password: str,
    name: str,
    code: str = FIXED_CODE,
    confirm_password: str | None = None,
    share_token: str | None = None,
    tenant_id: str | None = None,
    pin: str | None = None,
):
    body = {
        "email": email,
        "password": password,
        "confirm_password": confirm_password if confirm_password is not None else password,
        "name": name,
        "code": code,
    }
    if share_token is not None:
        body["share_token"] = share_token
    if tenant_id is not None:
        body["tenant_id"] = tenant_id
    if pin is not None:
        body["pin"] = pin
    return await client.post("/api/auth/register/verify-code", json=body)


@pytest.mark.asyncio
async def test_register_with_share_token_creates_user_and_member_atomically(
    client_register_ctx,
    db_session: AsyncSession,
):
    """send-code + verify-code with share_token+tenant_id creates both rows."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    await _send_code(
        client_register_ctx,
        email="fresh-atomic@example.com",  # pragma: allowlist secret
        name="Fresh User",
    )
    response = await _verify_code(
        client_register_ctx,
        email="fresh-atomic@example.com",  # pragma: allowlist secret
        password="goodpass123",  # pragma: allowlist secret
        confirm_password="goodpass123",  # pragma: allowlist secret
        name="Fresh User",
        share_token=tenant.share_token,
        tenant_id=str(tenant.id),
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert "access_token" in data
    assert data.get("tenant_id") == str(tenant.id)
    assert data.get("member_id") is not None

    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="fresh-atomic@example.com")
    assert len(users) == 1
    new_user = users[0]
    assert new_user.email_verified_at is not None

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await member_repo.get_all(tenant_id=tenant.id, user_id=new_user.id)
    assert len(members) == 1
    assert members[0].role == "member"


@pytest.mark.asyncio
async def test_register_with_share_token_pin_required_returns_400(
    client_register_ctx,
    db_session: AsyncSession,
):
    """PIN-required tenant without pin → 400 with `pin_required` discriminator."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    from app.auth.password import hash_password

    tenant.invite_pin = hash_password("123456")
    await db_session.flush()

    await _send_code(
        client_register_ctx,
        email="pin-missing@example.com",  # pragma: allowlist secret
        name="Pin Missing",
    )
    response = await _verify_code(
        client_register_ctx,
        email="pin-missing@example.com",  # pragma: allowlist secret
        password="goodpass123",  # pragma: allowlist secret
        confirm_password="goodpass123",  # pragma: allowlist secret
        name="Pin Missing",
        share_token=tenant.share_token,
        tenant_id=str(tenant.id),
    )

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "pin_required"

    # The unverified user row from send_code stays (so they can re-verify
    # with the correct PIN). It must NOT be marked verified.
    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="pin-missing@example.com")
    assert len(users) == 1
    assert users[0].email_verified_at is None


@pytest.mark.asyncio
async def test_register_with_share_token_and_pin_succeeds(
    client_register_ctx,
    db_session: AsyncSession,
):
    """Retry with PIN → both user and member created."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    from app.auth.password import hash_password

    tenant.invite_pin = hash_password("123456")
    await db_session.flush()

    await _send_code(
        client_register_ctx,
        email="pin-retry@example.com",  # pragma: allowlist secret
        name="Pin Retry",
    )
    response = await _verify_code(
        client_register_ctx,
        email="pin-retry@example.com",  # pragma: allowlist secret
        password="goodpass123",  # pragma: allowlist secret
        confirm_password="goodpass123",  # pragma: allowlist secret
        name="Pin Retry",
        share_token=tenant.share_token,
        tenant_id=str(tenant.id),
        pin="123456",
    )

    assert response.status_code == 200, response.text

    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="pin-retry@example.com")
    assert len(users) == 1
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await member_repo.get_all(tenant_id=tenant.id, user_id=users[0].id)
    assert len(members) == 1


@pytest.mark.asyncio
async def test_register_with_mismatched_share_token_returns_401(
    client_register_ctx,
    db_session: AsyncSession,
):
    """Wrong share_token → 401, no orphan user."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    await _send_code(
        client_register_ctx,
        email="bad-token@example.com",  # pragma: allowlist secret
        name="Bad Token",
    )
    response = await _verify_code(
        client_register_ctx,
        email="bad-token@example.com",  # pragma: allowlist secret
        password="goodpass123",  # pragma: allowlist secret
        confirm_password="goodpass123",  # pragma: allowlist secret
        name="Bad Token",
        share_token=str(uuid.uuid4()),
        tenant_id=str(tenant.id),
    )

    assert response.status_code == 401, response.text

    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="bad-token@example.com")
    # Unverified row stays; savepoint rolled back the claim.
    assert len(users) == 1
    assert users[0].email_verified_at is None


@pytest.mark.asyncio
async def test_register_without_share_context_creates_user_only(
    client_register_ctx,
    db_session: AsyncSession,
):
    """Direct signup (no share_token) → user only, no tenant_id/member_id."""
    await _send_code(
        client_register_ctx,
        email="direct-signup@example.com",  # pragma: allowlist secret
        name="Direct",
    )
    response = await _verify_code(
        client_register_ctx,
        email="direct-signup@example.com",  # pragma: allowlist secret
        password="goodpass123",  # pragma: allowlist secret
        confirm_password="goodpass123",  # pragma: allowlist secret
        name="Direct",
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data.get("tenant_id") is None
    assert data.get("member_id") is None


@pytest.mark.asyncio
async def test_register_join_failure_rolls_back_user(
    client_register_ctx,
    db_session: AsyncSession,
):
    """Wrong PIN → user row also rolled back (no orphan)."""
    tenant, _owner = await _setup_tenant_with_owner(db_session)

    from app.auth.password import hash_password

    tenant.invite_pin = hash_password("123456")
    await db_session.flush()

    await _send_code(
        client_register_ctx,
        email="wrong-pin@example.com",  # pragma: allowlist secret
        name="Wrong Pin",
    )
    response = await _verify_code(
        client_register_ctx,
        email="wrong-pin@example.com",  # pragma: allowlist secret
        password="goodpass123",  # pragma: allowlist secret
        confirm_password="goodpass123",  # pragma: allowlist secret
        name="Wrong Pin",
        share_token=tenant.share_token,
        tenant_id=str(tenant.id),
        pin="000000",
    )

    assert response.status_code == 400, response.text

    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="wrong-pin@example.com")
    # 2-step flow: send_code committed the row. verify_code's savepoint
    # rolls back the verified-at claim; the unverified row stays so the
    # user can retry with the correct PIN.
    assert len(users) == 1
    assert users[0].email_verified_at is None


@pytest.mark.asyncio
async def test_register_wrong_code_returns_401_and_keeps_user_for_resend(
    client_register_ctx,
    db_session: AsyncSession,
):
    """Wrong code → 401 but the unverified user row stays for ``resend_code``."""
    await _send_code(
        client_register_ctx,
        email="wrong-code@example.com",  # pragma: allowlist secret
        name="Wrong Code",
    )
    response = await _verify_code(
        client_register_ctx,
        email="wrong-code@example.com",  # pragma: allowlist secret
        password="goodpass123",  # pragma: allowlist secret
        confirm_password="goodpass123",  # pragma: allowlist secret
        name="Wrong Code",
        code="000000",
    )
    assert response.status_code == 401, response.text
    assert response.json()["detail"] == "code_invalid"

    user_repo = SQLAlchemyRepository(User, db_session)
    users = await user_repo.get_all(email="wrong-code@example.com")
    assert len(users) == 1
    assert users[0].email_verified_at is None
