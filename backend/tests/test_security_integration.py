"""End-to-end security integration tests.

Covers the fixes from the ak:security audit:
- F4: per-IP vote limiter
- F5: PIN validation policy (4–6 numeric digits)
- F7: refresh-token rotation with jti denylist (one-time-use)
- F7: password_version rotation invalidates issued access tokens

Each test exercises the full HTTP path through `client` so router
middleware (rate limit, JWT verification, dependency injection) is on.
"""
from __future__ import annotations

import uuid

import jwt
import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import jwt as jwt_module
from app.auth.jwt import create_token
from app.middleware.ghost_rate_limit import limiter
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User


# --- helpers --------------------------------------------------------------


def _ghost_headers(member: TenantMember) -> dict:
    sub = str(member.user_id) if member.user_id else str(member.id)
    token = create_token(
        user_id=sub,
        extra_payload={
            "member_id": str(member.id),
            "tenant_id": str(member.tenant_id),
            "role": "ghost",
        },
    )
    return {"Authorization": f"Bearer {token}"}


def _share_query(test_tenant: Tenant) -> dict:
    return {
        "tenant_id": str(test_tenant.id),
        "share_token": str(test_tenant.share_token),
    }


@pytest_asyncio.fixture(autouse=True)
async def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


# --- F5 PIN policy --------------------------------------------------------


@pytest.mark.asyncio
class TestPinValidation:
    """set-pin / change-pin must reject anything outside 4–6 numeric digits."""

    async def test_set_pin_rejects_three_digits(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Short Pin",
            phone="0909000101",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/set-pin",
            params=_share_query(test_tenant),
            json={"member_id": str(ghost.id), "phone": ghost.phone, "pin": "123"},
        )
        assert r.status_code == 422

    async def test_set_pin_rejects_seven_digits(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Long Pin",
            phone="0909000102",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/set-pin",
            params=_share_query(test_tenant),
            json={
                "member_id": str(ghost.id),
                "phone": ghost.phone,
                "pin": "1234567",
            },
        )
        assert r.status_code == 422

    async def test_set_pin_rejects_alphabetic(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Alpha Pin",
            phone="0909000103",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/set-pin",
            params=_share_query(test_tenant),
            json={
                "member_id": str(ghost.id),
                "phone": ghost.phone,
                "pin": "abcd",
            },
        )
        assert r.status_code == 422

    async def test_set_pin_rejects_four_digits(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Four Pin",
            phone="0909000104",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/set-pin",
            params=_share_query(test_tenant),
            json={
                "member_id": str(ghost.id),
                "phone": ghost.phone,
                "pin": "1234",
            },
        )
        assert r.status_code == 422, r.text

    async def test_set_pin_accepts_six_digits(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Six Pin",
            phone="0909000105",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/set-pin",
            params=_share_query(test_tenant),
            json={
                "member_id": str(ghost.id),
                "phone": ghost.phone,
                "pin": "123456",
            },
        )
        assert r.status_code == 200, r.text

    async def test_change_pin_rejects_short_new_pin(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Change Pin Short",
            phone="0909000106",
            pin="123456",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/change-pin",
            params=_share_query(test_tenant),
            headers=_ghost_headers(ghost),
            json={"old_pin": "123456", "new_pin": "12"},
        )
        assert r.status_code == 422


# --- F7 refresh rotation + jti denylist -----------------------------------


class _FakeRevocationStore:
    """In-memory replacement for the Redis denylist so tests can assert
    one-time-use semantics without a live Redis instance."""

    def __init__(self) -> None:
        self._revoked: dict[str, int] = {}

    async def revoke(self, jti: str, ttl_seconds: int) -> None:
        if ttl_seconds > 0:
            self._revoked[jti] = ttl_seconds

    async def is_revoked(self, jti: str) -> bool:
        return jti in self._revoked


@pytest.mark.asyncio
class TestRefreshTokenRotation:
    """Refresh tokens must be one-time-use. Old jti is denylisted on rotate."""

    async def test_replayed_refresh_token_is_rejected(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_user: User,
    ):
        # Patch Redis-backed revocation paths with in-memory store so we
        # can assert the denylist actually fires during HTTP refresh.
        store = _FakeRevocationStore()

        async def _revoke(jti: str, ttl_seconds: int) -> None:
            await store.revoke(jti, ttl_seconds)

        async def _is_revoked(jti: str) -> bool:
            return await store.is_revoked(jti)

        monkey = pytest.MonkeyPatch()
        monkey.setattr(jwt_module, "_revoke_in_redis", _revoke)
        monkey.setattr(jwt_module, "_is_revoked", _is_revoked)
        try:
            # Login
            reg = await client.post(
                "/api/auth/register",
                json={
                    "email": "rotate-int@example.com",
                    "password": "password123",  # pragma: allowlist secret
                    "name": "Rotate Integration",
                },
            )
            assert reg.status_code in (200, 201), reg.text
            access1 = reg.json()["access_token"]
            old_refresh = reg.json()["refresh_token"]

            # First refresh: succeeds, mints new pair, revokes old jti.
            refresh1 = await client.post(
                "/api/auth/refresh", json={"refresh_token": old_refresh}
            )
            assert refresh1.status_code == 200, refresh1.text
            new_refresh = refresh1.json()["refresh_token"]
            assert new_refresh != old_refresh

            # Replay old refresh: must fail — its jti was just revoked.
            replay = await client.post(
                "/api/auth/refresh", json={"refresh_token": old_refresh}
            )
            assert replay.status_code == 401, replay.text
            assert "Invalid refresh token" in replay.json()["detail"]

            # Sanity: new refresh still works.
            refresh2 = await client.post(
                "/api/auth/refresh", json={"refresh_token": new_refresh}
            )
            assert refresh2.status_code == 200, refresh2.text
        finally:
            monkey.undo()


# --- F7 password_version rotation invalidates access token ----------------


@pytest.mark.asyncio
class TestPasswordVersionInvalidatesAccess:
    """Bumping password_version must invalidate access tokens issued
    before the bump (covers stolen-token + forced-logout scenarios)."""

    async def test_password_change_invalidates_old_access_token(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
    ):
        # Register + login.
        reg = await client.post(
            "/api/auth/register",
            json={
                "email": "pwver-int@example.com",
                "password": "password123",  # pragma: allowlist secret
                "name": "PwVer",
            },
        )
        assert reg.status_code in (200, 201), reg.text
        old_access = reg.json()["access_token"]

        # Bump password_version directly (simulates change-password path).
        from sqlalchemy import update

        from app.models.user import User as UserModel

        await db_session.execute(
            update(UserModel)
            .where(UserModel.email == "pwver-int@example.com")
            .values(password_version=UserModel.password_version + 1)
        )
        await db_session.commit()

        # Old access token must now be rejected.
        me = await client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {old_access}"}
        )
        assert me.status_code == 401, me.text


# --- F4 vote limiter ------------------------------------------------------


@pytest.mark.asyncio
class TestVoteRateLimit:
    """Voting is capped at 30/hr per IP. The 31st vote must return 429."""

    async def test_thirty_first_vote_returns_429(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Vote Limiter Ghost",
            phone="0909000201",
            pin="123456",
        )
        db_session.add(ghost)
        await db_session.flush()

        # Create an event so the vote has a target.
        from app.models.event import Event

        event = Event(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            title="Vote Limit Event",
            start_time=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        )
        db_session.add(event)
        await db_session.flush()

        url = f"/api/ghost/events/{event.id}/vote"
        params = _share_query(test_tenant)
        headers = _ghost_headers(ghost)

        # First 30 votes from same IP must pass through (vote itself is
        # idempotent so all return 201).
        for i in range(30):
            r = await client.post(url, params=params, headers=headers)
            assert r.status_code == 201, (
                f"vote {i + 1} expected 201 got {r.status_code}: {r.text}"
            )

        # 31st must be blocked.
        blocked = await client.post(url, params=params, headers=headers)
        assert blocked.status_code == 429
        assert "Too many" in blocked.json()["detail"]
