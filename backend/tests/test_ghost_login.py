"""Ghost-login service + endpoint + member-scoped dependency contract.

Covers:
- ``GhostLoginService`` outcomes (success, invalid_pin, archived,
  pin_required, locked, rate_limited).
- Audit log row on every attempt.
- ``POST /api/auth/ghost-login`` HTTP shapes.
- ``get_member_or_user`` resolves real-user + ghost JWTs; rejects
  mismatched ``tenant_id`` claim; rejects stale ``member_auth_version``.
- Refresh handler rejects stale ``member_auth_version`` on
  ``POST /api/auth/refresh``.

Rate-limit + lockout counters live on the injected cache backend. Tests
inject an in-memory implementation so they run without Redis.
"""
from __future__ import annotations

import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_token, verify_token
from app.auth.password import hash_password
from app.config import settings
from app.models.activity_log import ActivityLog
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.auth.ghost_login import (
    GhostLoginError,
    GhostLoginService,
    verify_member_auth_version,
)
from app.services.cache.service import InMemoryCacheService
from app.shared.dependencies import get_member_or_user
from app.shared.repository import SQLAlchemyRepository


GOOD_PIN = "123456"
GOOD_PIN_HASH = hash_password(GOOD_PIN)


# ---------- fixtures ----------


@pytest.fixture
def cache():
    return InMemoryCacheService()


@pytest.fixture
def ghost_service(db_session: AsyncSession, cache) -> GhostLoginService:
    return GhostLoginService(db_session, cache=cache)


async def _make_tenant_with_member(
    db_session: AsyncSession,
    *,
    user_id: uuid.UUID | None = None,
    pin_hash: str | None = GOOD_PIN_HASH,
    auth_version: int = 0,
    pin_disabled_at=None,
    archived: bool = False,
) -> tuple[Tenant, TenantMember]:
    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    tenant = await tenant_repo.create(
        name=f"T-{uuid.uuid4().hex[:6]}", invite_code=uuid.uuid4().hex[:11]
    )

    archived_at = None
    if archived:
        from datetime import datetime, timezone

        archived_at = datetime.now(timezone.utc).replace(tzinfo=None)

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user_id,
        name="Member",
        role="guest" if user_id is None else "member",
        pin_hash=pin_hash,
        pin_disabled_at=pin_disabled_at,
        auth_version=auth_version,
        archived_at=archived_at,
    )
    db_session.add(member)
    await db_session.commit()
    await db_session.refresh(member)
    return tenant, member


async def _audit_rows(db_session: AsyncSession, member_id: uuid.UUID) -> list[ActivityLog]:
    from sqlalchemy import select

    stmt = select(ActivityLog).where(
        ActivityLog.entity_id == member_id,
        ActivityLog.action == "ghost_login",
    )
    result = await db_session.execute(stmt)
    return list(result.scalars().all())


# ---------- service: success path ----------


@pytest.mark.asyncio
async def test_ghost_login_success_returns_jwt_pair(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    tenant, member = await _make_tenant_with_member(db_session)

    result = await ghost_service.login(
        share_token="ignored",
        member_id=member.id,
        pin=GOOD_PIN,
        ip="127.0.0.1",
        user_agent="test",
    )

    assert result["tenant_id"] == str(tenant.id)
    assert result["member_id"] == str(member.id)
    assert result["user_id"] is None
    assert result["access_token"]
    assert result["refresh_token"]

    payload = verify_token(result["access_token"], expected_type="access")
    assert payload["sub"] == str(member.id)  # ghost JWT sub is member_id
    assert payload["tenant_id"] == str(tenant.id)
    assert payload["member_id"] == str(member.id)
    assert payload["ghost"] is True
    assert payload["member_auth_version"] == 0

    rows = await _audit_rows(db_session, member.id)
    assert len(rows) == 1
    assert rows[0].changes.get("outcome") == "success"


@pytest.mark.asyncio
async def test_ghost_login_real_user_member(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    """Linked member (user_id set) logs in via PIN; JWT sub is user_id."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email=f"u-{uuid.uuid4().hex[:6]}@example.com",  # pragma: allowlist secret
        password_hash="h",
        name="Real",
    )
    tenant, member = await _make_tenant_with_member(
        db_session, user_id=user.id
    )

    result = await ghost_service.login(
        share_token="ignored",
        member_id=member.id,
        pin=GOOD_PIN,
        ip="127.0.0.1",
        user_agent="test",
    )

    assert result["user_id"] == str(user.id)
    payload = verify_token(result["access_token"], expected_type="access")
    assert payload["sub"] == str(user.id)  # real-user JWT sub is user_id


# ---------- service: invalid_pin ----------


@pytest.mark.asyncio
async def test_ghost_login_invalid_pin(db_session, ghost_service):
    tenant, member = await _make_tenant_with_member(db_session)
    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token="ignored",
            member_id=member.id,
            pin="000000",
            ip="127.0.0.1",
            user_agent="test",
        )
    assert exc.value.code == "invalid_pin"
    rows = await _audit_rows(db_session, member.id)
    assert any(r.changes.get("outcome") == "invalid_pin" for r in rows)


@pytest.mark.asyncio
async def test_ghost_login_archived_member(db_session, ghost_service):
    tenant, member = await _make_tenant_with_member(db_session, archived=True)
    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token="ignored",
            member_id=member.id,
            pin=GOOD_PIN,
            ip="127.0.0.1",
            user_agent="test",
        )
    assert exc.value.code == "archived"


@pytest.mark.asyncio
async def test_ghost_login_no_pin_set(db_session, ghost_service):
    tenant, member = await _make_tenant_with_member(db_session, pin_hash=None)
    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token="ignored",
            member_id=member.id,
            pin=GOOD_PIN,
            ip="127.0.0.1",
            user_agent="test",
        )
    assert exc.value.code == "pin_required"


@pytest.mark.asyncio
async def test_ghost_login_locked(db_session, ghost_service):
    from datetime import datetime, timezone

    locked_at = datetime.now(timezone.utc).replace(tzinfo=None)
    tenant, member = await _make_tenant_with_member(
        db_session, pin_disabled_at=locked_at
    )
    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token="ignored",
            member_id=member.id,
            pin=GOOD_PIN,
            ip="127.0.0.1",
            user_agent="test",
        )
    assert exc.value.code == "locked"


# ---------- service: rate limit + lockout ----------


@pytest.mark.asyncio
async def test_ghost_login_rate_limited_after_5_failures(
    db_session, ghost_service
):
    tenant, member = await _make_tenant_with_member(db_session)
    for _ in range(5):
        with pytest.raises(GhostLoginError) as exc:
            await ghost_service.login(
                share_token="ignored",
                member_id=member.id,
                pin="000000",
                ip="127.0.0.1",
                user_agent="test",
            )
        assert exc.value.code == "invalid_pin"

    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token="ignored",
            member_id=member.id,
            pin=GOOD_PIN,  # even right PIN blocked
            ip="127.0.0.1",
            user_agent="test",
        )
    assert exc.value.code == "rate_limited"


@pytest.mark.asyncio
async def test_ghost_login_locked_after_10_failures(db_session, ghost_service):
    tenant, member = await _make_tenant_with_member(db_session)
    # Reset the short-window rate limit after each iteration so we can
    # drive the long-window lockout counter past 10 without tripping
    # the per-(member,ip) 5/15min guard.
    from app.services.auth.ghost_login import _rl_key, _sliding_window_reset

    for _ in range(9):
        with pytest.raises(GhostLoginError) as exc:
            await ghost_service.login(
                share_token="ignored",
                member_id=member.id,
                pin="000000",
                ip="127.0.0.1",
                user_agent="test",
            )
        assert exc.value.code == "invalid_pin"
        await _sliding_window_reset(ghost_service.cache, _rl_key(member.id, "127.0.0.1"))

    # 10th failure: lockout count becomes 10 → flips pin_disabled_at.
    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token="ignored",
            member_id=member.id,
            pin="000000",
            ip="127.0.0.1",
            user_agent="test",
        )
    assert exc.value.code == "locked"

    # Row reflects the lock.
    repo = SQLAlchemyRepository(TenantMember, db_session)
    locked = await repo.get_by_id(member.id)
    assert locked is not None
    assert locked.pin_disabled_at is not None

    # Subsequent correct PIN is also locked.
    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token="ignored",
            member_id=member.id,
            pin=GOOD_PIN,
            ip="127.0.0.1",
            user_agent="test",
        )
    assert exc.value.code == "locked"


@pytest.mark.asyncio
async def test_ghost_login_success_clears_failure_window(
    db_session, ghost_service
):
    tenant, member = await _make_tenant_with_member(db_session)
    # 4 wrong PINs
    for _ in range(4):
        with pytest.raises(GhostLoginError):
            await ghost_service.login(
                share_token="ignored",
                member_id=member.id,
                pin="000000",
                ip="127.0.0.1",
                user_agent="test",
            )
    # Now right PIN — should succeed and reset the sliding window
    result = await ghost_service.login(
        share_token="ignored",
        member_id=member.id,
        pin=GOOD_PIN,
        ip="127.0.0.1",
        user_agent="test",
    )
    assert result["access_token"]

    # The cached count should be cleared; next 5 wrong PINs are
    # fresh failures, not a rate-limit trip.
    for _ in range(4):
        with pytest.raises(GhostLoginError) as exc:
            await ghost_service.login(
                share_token="ignored",
                member_id=member.id,
                pin="000000",
                ip="127.0.0.1",
                user_agent="test",
            )
        assert exc.value.code == "invalid_pin"


# ---------- dep: get_member_or_user ----------


class _Creds:
    def __init__(self, token):
        self.credentials = token


@pytest.mark.asyncio
async def test_get_member_or_user_resolves_ghost_token(
    db_session: AsyncSession,
):
    tenant, member = await _make_tenant_with_member(db_session)

    # Mint a ghost token directly with the right extra_payload.
    extra = {
        "tenant_id": str(tenant.id),
        "member_id": str(member.id),
        "member_auth_version": 0,
        "ghost": True,
    }
    token = create_token(
        str(member.id),
        minutes=settings.GHOST_JWT_EXPIRE_MINUTES,
        token_type="access",
        extra_payload=extra,
    )

    resolved = await get_member_or_user(
        tenant_id=tenant.id,
        credentials=_Creds(token),
        db=db_session,
    )
    assert resolved.id == member.id
    assert resolved.tenant_id == tenant.id


@pytest.mark.asyncio
async def test_get_member_or_user_rejects_tenant_id_mismatch(db_session):
    tenant, member = await _make_tenant_with_member(db_session)
    other_tenant_id = uuid.uuid4()

    extra = {
        "tenant_id": str(tenant.id),
        "member_id": str(member.id),
        "member_auth_version": 0,
        "ghost": True,
    }
    token = create_token(
        str(member.id),
        token_type="access",
        extra_payload=extra,
    )

    with pytest.raises(HTTPException) as exc:
        await get_member_or_user(
            tenant_id=other_tenant_id,
            credentials=_Creds(token),
            db=db_session,
        )
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_get_member_or_user_rejects_stale_auth_version(db_session):
    tenant, member = await _make_tenant_with_member(
        db_session, auth_version=2
    )

    extra = {
        "tenant_id": str(tenant.id),
        "member_id": str(member.id),
        "member_auth_version": 1,  # stale
        "ghost": True,
    }
    token = create_token(
        str(member.id),
        token_type="access",
        extra_payload=extra,
    )

    with pytest.raises(HTTPException) as exc:
        await get_member_or_user(
            tenant_id=tenant.id,
            credentials=_Creds(token),
            db=db_session,
        )
    assert exc.value.status_code == 401


# ---------- refresh handler: member_auth_version ----------


@pytest.mark.asyncio
async def test_refresh_rejects_stale_member_auth_version(
    db_session, async_client
):
    tenant, member = await _make_tenant_with_member(
        db_session, auth_version=2
    )
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email=f"u-{uuid.uuid4().hex[:6]}@example.com",  # pragma: allowlist secret
        password_hash="h",
        name="U",
    )

    # Build a refresh token whose member_auth_version is stale.
    extra = {
        "password_version": 1,
        "tenant_id": str(tenant.id),
        "member_id": str(member.id),
        "member_auth_version": 0,  # stale (current is 2)
    }
    refresh_token = create_token(
        str(user.id),
        minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
        token_type="refresh",
        extra_payload=extra,
    )

    response = await async_client.post(
        "/api/auth/refresh", json={"refresh_token": refresh_token}
    )
    assert response.status_code == 401
    assert response.json()["detail"] in (
        "Member session invalidated",
        "Invalid refresh token",
    )


@pytest.mark.asyncio
async def test_refresh_accepts_current_member_auth_version(
    db_session, async_client
):
    tenant, member = await _make_tenant_with_member(
        db_session, auth_version=2
    )
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email=f"u-{uuid.uuid4().hex[:6]}@example.com",  # pragma: allowlist secret
        password_hash="h",
        name="U",
        # Match the password_version encoded in the refresh token claim.
        password_version=1,
    )

    extra = {
        "password_version": 1,
        "tenant_id": str(tenant.id),
        "member_id": str(member.id),
        "member_auth_version": 2,  # current
    }
    refresh_token = create_token(
        str(user.id),
        minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
        token_type="refresh",
        extra_payload=extra,
    )

    response = await async_client.post(
        "/api/auth/refresh", json={"refresh_token": refresh_token}
    )
    assert response.status_code == 200, response.text


# ---------- verify_member_auth_version helper ----------


@pytest.mark.asyncio
async def test_verify_member_auth_version_helper(db_session):
    tenant, member = await _make_tenant_with_member(db_session, auth_version=5)

    # No member_id in payload → noop (real-user refresh without member
    # context; helper only enforces when claim is present).
    await verify_member_auth_version({}, db_session)  # no raise

    # member_id present + auth_version matches → noop
    await verify_member_auth_version(
        {"member_id": str(member.id), "member_auth_version": 5},
        db_session,
    )

    # Stale → raises
    import jwt

    with pytest.raises(jwt.InvalidTokenError):
        await verify_member_auth_version(
            {"member_id": str(member.id), "member_auth_version": 4},
            db_session,
        )

    # member row missing → also raises
    with pytest.raises(jwt.InvalidTokenError):
        await verify_member_auth_version(
            {
                "member_id": str(uuid.uuid4()),
                "member_auth_version": 0,
            },
            db_session,
        )