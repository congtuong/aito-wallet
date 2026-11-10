"""Atomic phone-match ghost-merge on share-context register.

When a real user registers via ``/api/auth/register/verify-code`` with
share context (a target tenant) and an active ghost row in that tenant
shares the same E.164 phone, the ghost becomes the user's member row:

- ``user_id`` flips from NULL to the new user id.
- ``pin_hash`` and ``pin_disabled_at`` are NULLed.
- ``auth_version`` is bumped by 1 so any outstanding ghost JWT for the
  pre-merge member is rejected.

The whole operation runs inside the same transaction as the user
insert + claim — a join failure rolls back the user row.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.password import hash_password
from courtpay.models.activity_log import ActivityLog
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.shared.repository import SQLAlchemyRepository


SHARE_PHONE = "+84912345678"


@pytest.mark.asyncio
async def test_share_register_merges_matching_ghost(db_session, async_client, monkeypatch):
    """Ghost row with same phone becomes linked to the new user."""
    from tests.conftest import register_user_via_api

    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    share_token = uuid.uuid4().hex
    tenant = await tenant_repo.create(
        name="Merge Club",
        invite_code=uuid.uuid4().hex[:11],
        share_token=share_token,
    )

    ghost = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Pre-Account",
        role="guest",
        phone=SHARE_PHONE,
        pin_hash=hash_password("111111"),
        pin_disabled_at=None,
        auth_version=0,
    )
    db_session.add(ghost)
    await db_session.commit()
    await db_session.refresh(ghost)
    initial_ghost_id = ghost.id

    body = await register_user_via_api(
        async_client,
        email=f"merge-{uuid.uuid4().hex[:6]}@example.com",
        phone=SHARE_PHONE,
        name="Real User",
        share_token=share_token,
        tenant_id=str(tenant.id),
        monkeypatch=monkeypatch,
    )

    # The same ghost row is now linked to the new user; no duplicate.
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    same = await member_repo.get_by_id(initial_ghost_id)
    assert same is not None
    assert same.user_id is not None
    assert str(same.user_id) == body["user_id"]
    assert same.pin_hash is None
    assert same.pin_disabled_at is None
    assert same.auth_version == 1


@pytest.mark.asyncio
async def test_share_register_no_ghost_match_leaves_member_alone(
    db_session, async_client, monkeypatch
):
    """Phone mismatch → merge is skipped; fresh member row created."""
    from tests.conftest import register_user_via_api

    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    share_token = uuid.uuid4().hex
    tenant = await tenant_repo.create(
        name="Solo Club",
        invite_code=uuid.uuid4().hex[:11],
        share_token=share_token,
    )

    # Existing ghost at a different phone — should NOT be touched.
    other = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Other",
        role="guest",
        phone="+84987654321",
        pin_hash=hash_password("222222"),
        auth_version=0,
    )
    db_session.add(other)
    await db_session.commit()
    await db_session.refresh(other)

    body = await register_user_via_api(
        async_client,
        email=f"solo-{uuid.uuid4().hex[:6]}@example.com",
        phone="+849111111111",
        name="Solo User",
        share_token=share_token,
        tenant_id=str(tenant.id),
        monkeypatch=monkeypatch,
    )

    # Other ghost untouched.
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    same = await member_repo.get_by_id(other.id)
    assert same is not None
    assert same.user_id is None
    assert same.pin_hash is not None
    assert same.auth_version == 0

    # New user got a fresh member row.
    from courtpay.models.user import User

    user_repo = SQLAlchemyRepository(User, db_session)
    new_user = await user_repo.get_by_id(uuid.UUID(body["user_id"]))
    rows = await member_repo.get_all(tenant_id=tenant.id, user_id=new_user.id)
    assert len(rows) == 1
    assert rows[0].id != other.id


@pytest.mark.asyncio
async def test_share_register_merge_writes_audit(db_session, async_client, monkeypatch):
    from tests.conftest import register_user_via_api

    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    share_token = uuid.uuid4().hex
    tenant = await tenant_repo.create(
        name="Audit Club",
        invite_code=uuid.uuid4().hex[:11],
        share_token=share_token,
    )

    ghost = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Phantom",
        role="guest",
        phone=SHARE_PHONE,
        pin_hash=hash_password("333333"),
        auth_version=0,
    )
    db_session.add(ghost)
    await db_session.commit()
    await db_session.refresh(ghost)

    await register_user_via_api(
        async_client,
        email=f"audit-{uuid.uuid4().hex[:6]}@example.com",
        phone=SHARE_PHONE,
        name="Audited",
        share_token=share_token,
        tenant_id=str(tenant.id),
        monkeypatch=monkeypatch,
    )

    stmt = select(ActivityLog).where(
        ActivityLog.action == "ghost_merged",
        ActivityLog.entity_id == ghost.id,
    )
    result = await db_session.execute(stmt)
    rows = list(result.scalars().all())
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_share_register_merge_invalidates_old_ghost_jwt(
    db_session, async_client, monkeypatch
):
    """A ghost JWT minted before the merge is rejected post-merge."""
    from courtpay.auth.jwt import create_token, verify_token
    from tests.conftest import register_user_via_api

    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    share_token = uuid.uuid4().hex
    tenant = await tenant_repo.create(
        name="Stale Club",
        invite_code=uuid.uuid4().hex[:11],
        share_token=share_token,
    )

    ghost = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Stale",
        role="guest",
        phone=SHARE_PHONE,
        pin_hash=hash_password("444444"),
        auth_version=0,
    )
    db_session.add(ghost)
    await db_session.commit()
    await db_session.refresh(ghost)

    # Mint a ghost JWT at the old auth_version=0.
    extra = {
        "tenant_id": str(tenant.id),
        "member_id": str(ghost.id),
        "member_auth_version": 0,
        "ghost": True,
    }
    stale_token = create_token(
        str(ghost.id),
        token_type="access",
        extra_payload=extra,
    )

    # Trigger the merge.
    await register_user_via_api(
        async_client,
        email=f"stale-{uuid.uuid4().hex[:6]}@example.com",
        phone=SHARE_PHONE,
        name="Stale-User",
        share_token=share_token,
        tenant_id=str(tenant.id),
        monkeypatch=monkeypatch,
    )

    # The pre-merge JWT must now be rejected — auth_version bumped to 1.
    from courtpay.config import settings
    from courtpay.shared.dependencies import get_member_or_user

    class _Creds:
        credentials = stale_token

    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        await get_member_or_user(
            tenant_id=tenant.id,
            credentials=_Creds(),
            db=db_session,
        )
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_share_register_merge_rolls_back_user_on_pin_mismatch(
    db_session, async_client, monkeypatch
):
    """Bad invite PIN during merge → user creation rolled back."""
    from courtpay.models.user import User
    from courtpay.services.auth.verification_service import VerificationService

    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    share_token = uuid.uuid4().hex
    tenant = await tenant_repo.create(
        name="Pin Club",
        invite_code=uuid.uuid4().hex[:11],
        share_token=share_token,
    )
    from courtpay.auth.password import hash_password

    tenant.invite_pin = hash_password("999999")
    db_session.add(tenant)
    await db_session.commit()

    ghost = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Phantom",
        role="guest",
        phone=SHARE_PHONE,
        pin_hash=hash_password("555555"),
        auth_version=0,
    )
    db_session.add(ghost)
    await db_session.commit()

    async def noop_send_email(self, *, to_email, name, code):
        return True

    monkeypatch.setattr(VerificationService, "_send_email", noop_send_email)
    monkeypatch.setattr(
        VerificationService, "_generate_code", lambda self: "482910"
    )

    email = f"pin-{uuid.uuid4().hex[:6]}@example.com"
    send = await async_client.post(
        "/api/auth/register/send-code", json={"email": email, "name": "Pin"}
    )
    assert send.status_code == 202, send.text

    verify = await async_client.post(
        "/api/auth/register/verify-code",
        json={
            "email": email,
            "password": "SecurePass123!",  # pragma: allowlist secret
            "confirm_password": "SecurePass123!",  # pragma: allowlist secret
            "name": "Pin",
            "code": "482910",
            "share_token": share_token,
            "tenant_id": str(tenant.id),
            "pin": "000000",  # wrong
        },
    )
    assert verify.status_code in (400, 401), verify.text

    # User row stays (created in send-code) but the verify claim is
    # rolled back inside the savepoint — email_verified_at must be NULL
    # so the user can retry with the right PIN.
    from sqlalchemy import select

    result = await db_session.execute(select(User).where(User.email == email))
    users = list(result.scalars().all())
    assert len(users) == 1
    assert users[0].email_verified_at is None

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    same = await member_repo.get_by_id(ghost.id)
    assert same is not None
    assert same.user_id is None
    assert same.pin_hash is not None
    assert same.auth_version == 0
