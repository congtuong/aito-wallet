"""A member sets, initializes or changes their own sign-in PIN.

The PIN is what a member types at the group's shared link, together with
their phone number. It is theirs to choose, and theirs to change — the
admin issuing one is the fallback, not the only way.

Covers:

- a member with no PIN sets one (no old PIN to present);
- a member who already has one must present it, or the change is refused;
- the new PIN works and the old one stops working;
- the change is refused when the PIN is not six digits;
- the change touches only the caller's own row;
- an admin can set a chosen PIN for a member; a non-admin cannot.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import create_token
from courtpay.auth.password import hash_password, verify_password
from courtpay.database import get_db
from courtpay.main import app
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.shared.repository import SQLAlchemyRepository

PIN = "246813"


async def _fixture(
    db_session: AsyncSession,
    *,
    pin_hash: str | None,
    role: str = "member",
    linked_account: bool = True,
) -> tuple[User, Tenant, TenantMember]:
    """A tenant with one member, optionally with a PIN and an account."""
    user = User(
        id=uuid.uuid4(),
        name="Member",
        email=f"member-{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("SecurePass123!"),  # pragma: allowlist secret
        phone="+84901010101",
        email_verified_at=__import__("datetime").datetime.utcnow(),
    )
    db_session.add(user)
    tenant = Tenant(
        id=uuid.uuid4(),
        name="Pin Club",
        invite_code=uuid.uuid4().hex[:11],
        share_token=uuid.uuid4().hex,
    )
    db_session.add(tenant)
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user.id if linked_account else None,
        name="Member",
        role=role,
        phone="+84901010101",
        pin_hash=pin_hash,
        auth_version=0,
    )
    db_session.add(member)
    await db_session.commit()
    return user, tenant, member


async def _call(
    db_session: AsyncSession,
    method: str,
    path: str,
    token: str,
    json: dict | None = None,
) -> "AsyncClient":
    """One request against the app, with the test session wired in."""

    async def _override():
        yield db_session

    app.dependency_overrides[get_db] = _override
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.request(
                method, path, headers={"Authorization": f"Bearer {token}"}, json=json
            )
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_a_member_without_a_pin_sets_one(db_session: AsyncSession):
    """No old PIN exists, so none is asked for."""
    user, tenant, member = await _fixture(db_session, pin_hash=None)

    response = await _call(
        db_session,
        "POST",
        f"/api/tenants/{tenant.id}/members/me/pin",
        create_token(str(user.id)),
        json={"pin": PIN},
    )

    assert response.status_code == 200, response.text
    repo = SQLAlchemyRepository(TenantMember, db_session)
    fresh = await repo.get_by_id(member.id)
    assert verify_password(PIN, fresh.pin_hash)
    assert fresh.auth_version == 1


@pytest.mark.asyncio
async def test_changing_a_pin_needs_the_current_one(db_session: AsyncSession):
    """Changing a credential requires knowing the old one."""
    user, tenant, member = await _fixture(db_session, pin_hash=hash_password("111111"))

    without = await _call(
        db_session,
        "POST",
        f"/api/tenants/{tenant.id}/members/me/pin",
        create_token(str(user.id)),
        json={"pin": PIN},
    )
    assert without.status_code == 403, without.text
    assert without.json()["detail"] == "current_pin_required"

    wrong = await _call(
        db_session,
        "POST",
        f"/api/tenants/{tenant.id}/members/me/pin",
        create_token(str(user.id)),
        json={"pin": PIN, "current_pin": "999999"},
    )
    assert wrong.status_code == 403, wrong.text
    assert wrong.json()["detail"] == "invalid_current_pin"

    # The old PIN still works — nothing changed.
    repo = SQLAlchemyRepository(TenantMember, db_session)
    untouched = await repo.get_by_id(member.id)
    assert verify_password("111111", untouched.pin_hash)


@pytest.mark.asyncio
async def test_the_new_pin_works_and_the_old_one_stops(db_session: AsyncSession):
    """A changed PIN is a new credential."""
    user, tenant, member = await _fixture(db_session, pin_hash=hash_password("111111"))

    response = await _call(
        db_session,
        "POST",
        f"/api/tenants/{tenant.id}/members/me/pin",
        create_token(str(user.id)),
        json={"pin": PIN, "current_pin": "111111"},
    )

    assert response.status_code == 200, response.text
    repo = SQLAlchemyRepository(TenantMember, db_session)
    fresh = await repo.get_by_id(member.id)
    assert verify_password(PIN, fresh.pin_hash)
    assert not verify_password("111111", fresh.pin_hash)
    # The old session stops working: the auth version moved.
    assert fresh.auth_version == 1


@pytest.mark.asyncio
async def test_a_pin_that_is_not_six_digits_is_refused(db_session: AsyncSession):
    """The PIN is six digits — the same rule the tenant invite PIN uses."""
    user, tenant, member = await _fixture(db_session, pin_hash=None)

    for bad in ["12345", "1234567", "12a456", ""]:
        response = await _call(
            db_session,
            "POST",
            f"/api/tenants/{tenant.id}/members/me/pin",
            create_token(str(user.id)),
            json={"pin": bad},
        )
        assert response.status_code == 422, (bad, response.text)


@pytest.mark.asyncio
async def test_a_ghost_sets_their_own_pin(db_session: AsyncSession):
    """A member with no account changes the PIN they sign in with."""
    _, tenant, member = await _fixture(
        db_session, pin_hash=hash_password("111111"), linked_account=False
    )

    token = create_token(
        str(member.id),
        extra_payload={
            "tenant_id": str(tenant.id),
            "member_id": str(member.id),
            "member_auth_version": member.auth_version,
            "ghost": True,
        },
    )
    response = await _call(
        db_session,
        "POST",
        f"/api/tenants/{tenant.id}/members/me/pin",
        token,
        json={"pin": PIN, "current_pin": "111111"},
    )

    assert response.status_code == 200, response.text
    repo = SQLAlchemyRepository(TenantMember, db_session)
    fresh = await repo.get_by_id(member.id)
    assert verify_password(PIN, fresh.pin_hash)


@pytest.mark.asyncio
async def test_only_the_callers_own_row_is_touched(db_session: AsyncSession):
    """Setting your PIN must not reach another member's row."""
    user, tenant, member = await _fixture(db_session, pin_hash=None)
    other = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Someone Else",
        role="guest",
        phone="+84902020202",
        pin_hash=hash_password("111111"),
        auth_version=0,
    )
    db_session.add(other)
    await db_session.commit()

    response = await _call(
        db_session,
        "POST",
        f"/api/tenants/{tenant.id}/members/me/pin",
        create_token(str(user.id)),
        json={"pin": PIN},
    )
    assert response.status_code == 200, response.text

    repo = SQLAlchemyRepository(TenantMember, db_session)
    untouched = await repo.get_by_id(other.id)
    assert verify_password("111111", untouched.pin_hash)


@pytest.mark.asyncio
async def test_an_admin_sets_a_chosen_pin_for_a_member(db_session: AsyncSession):
    """The admin picks the digits when a member asks for specific ones."""
    admin_user, tenant, admin = await _fixture(
        db_session, pin_hash=None, role="admin"
    )
    target = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Target",
        role="guest",
        phone="+84903030303",
        pin_hash=None,
        auth_version=0,
    )
    db_session.add(target)
    await db_session.commit()

    response = await _call(
        db_session,
        "POST",
        f"/api/tenants/{tenant.id}/members/{target.id}/set-pin",
        create_token(str(admin_user.id)),
        json={"pin": PIN},
    )

    assert response.status_code == 200, response.text
    repo = SQLAlchemyRepository(TenantMember, db_session)
    fresh = await repo.get_by_id(target.id)
    assert verify_password(PIN, fresh.pin_hash)


@pytest.mark.asyncio
async def test_a_plain_member_cannot_set_someone_elses_pin(db_session: AsyncSession):
    """Only an admin sets another member's PIN."""
    user, tenant, member = await _fixture(db_session, pin_hash=None)
    target = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Target",
        role="guest",
        phone="+84904040404",
        pin_hash=hash_password("111111"),
        auth_version=0,
    )
    db_session.add(target)
    await db_session.commit()

    response = await _call(
        db_session,
        "POST",
        f"/api/tenants/{tenant.id}/members/{target.id}/set-pin",
        create_token(str(user.id)),
        json={"pin": PIN},
    )

    assert response.status_code == 403, response.text
    repo = SQLAlchemyRepository(TenantMember, db_session)
    untouched = await repo.get_by_id(target.id)
    assert verify_password("111111", untouched.pin_hash)
