"""Ghost-portal login service: rate limit + lockout + audit + JWT.

A "ghost" member (``TenantMember.user_id IS NULL``) authenticates with a
6-digit PIN. The same endpoint accepts linked real-user members as an
alternate auth — the JWT then carries ``sub=user_id`` so main-app
endpoints (``/t/new``, ``/api/tenants``) keep working.

Security model:

- 5 wrong PINs / 15 min per ``(member_id, ip)`` → 429.
- 10 wrong PINs / 24 h per ``member_id`` → ``pin_disabled_at`` set, 423.
- Every attempt (success + failure variant) → ``ghost_login`` audit row.
- JWT carries ``tenant_id``, ``member_id``, ``member_auth_version``,
  ``ghost=True``; the dep verifies all three on every member-scoped
  request. ``auth_version`` bumps on PIN change / clear / merge so a
  rotated PIN invalidates outstanding tokens.

The rate-limit and lockout counters live on an injectable cache
(``RedisCacheService`` in prod, ``InMemoryCacheService`` in tests). The
sliding window is approximated with a per-key JSON list of attempt times
pruned on each call; the contract is identical to a Redis sorted-set.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from datetime import timedelta

import bcrypt
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import create_token
from courtpay.config import settings
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cache.service import CacheService, InMemoryCacheService
from courtpay.shared.activity import log_activity
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.time import now_naive_utc


RATE_LIMIT_ATTEMPTS = 5
RATE_LIMIT_WINDOW = timedelta(minutes=15)
LOCKOUT_ATTEMPTS = 10
LOCKOUT_WINDOW = timedelta(hours=24)


class GhostLoginError(Exception):
    """Discriminated error so the route layer picks the right code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class _SlidingWindow:
    """Timestamp list with monotonic-window prune.

    Stored as a JSON list of epoch-seconds floats. Both Redis and the
    in-memory cache serialize via ``json.dumps`` / ``json.loads``; the
    format is portable.
    """

    times: list[float]


def _rl_key(member_id: uuid.UUID, ip: str) -> str:
    return f"ghost:rl:{member_id}:{ip}"


def _lock_key(member_id: uuid.UUID) -> str:
    return f"ghost:lock:{member_id}"


async def _load_window_times(cache: CacheService, key: str) -> list[float]:
    """Read the stored attempt timestamps for ``key``.

    A missing / unparsable entry is treated as an empty window.
    """
    raw = await cache.get(key)
    if not raw:
        return []
    try:
        times = json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, TypeError):
        return []
    return times


async def _sliding_window_count(
    cache: CacheService,
    key: str,
    window_seconds: int,
) -> int:
    """Prune entries older than the window, return remaining count."""
    cutoff = time.monotonic() - window_seconds
    times = await _load_window_times(cache, key)
    pruned = [t for t in times if t > cutoff]
    # Best-effort prune write-back; the cache may be in-memory and not
    # share state, but prod Redis is single-process here.
    await cache.set(key, json.dumps(pruned), expire=window_seconds)
    return len(pruned)


async def _sliding_window_append(
    cache: CacheService, key: str, window_seconds: int
) -> int:
    """Append ``now`` to the window; return the new count."""
    cutoff = time.monotonic() - window_seconds
    times = await _load_window_times(cache, key)
    times = [t for t in times if t > cutoff]
    times.append(time.monotonic())
    await cache.set(key, json.dumps(times), expire=window_seconds)
    return len(times)


async def _sliding_window_reset(cache: CacheService, key: str) -> None:
    await cache.set(key, json.dumps([]), expire=1)


async def verify_member_auth_version(payload: dict, db: AsyncSession) -> None:
    """Raise ``jwt.InvalidTokenError`` if a refresh / access token's
    ``member_auth_version`` claim is behind the live row.

    No-op when the payload has no ``member_id`` claim (pure real-user
    refresh without member context).
    """
    member_id_str = payload.get("member_id")
    if not member_id_str:
        return
    claimed_version = payload.get("member_auth_version", 0)
    repo = SQLAlchemyRepository(TenantMember, db)
    member = await repo.get_by_id(uuid.UUID(member_id_str))
    if member is None or member.auth_version != claimed_version:
        raise jwt.InvalidTokenError("Member session invalidated")


class GhostLoginService:
    def __init__(
        self,
        db: AsyncSession,
        cache: CacheService | None = None,
    ):
        self.db = db
        self.member_repo = SQLAlchemyRepository(TenantMember, db)
        self.cache = cache or InMemoryCacheService()

    async def login(
        self,
        *,
        share_token: str,
        member_id: uuid.UUID,
        pin: str,
        ip: str,
        user_agent: str,
    ) -> dict:
        member = await self.member_repo.get_by_id(member_id)
        if member is None:
            # Caller-supplied member_id that doesn't resolve — skip the
            # audit row (no tenant anchor). Surface the same code so the
            # rate-limiter can't be used to fingerprint valid member ids.
            raise GhostLoginError("invalid_pin")

        await self._reject_inactive_member(member, ip, user_agent)
        await self._enforce_rate_limit(member, ip, user_agent)
        await self._verify_pin(member, pin, ip, user_agent)
        await self._check_share_token(member, share_token, ip, user_agent)

        # Success path resets sliding windows.
        await _sliding_window_reset(self.cache, _rl_key(member.id, ip))
        await _sliding_window_reset(self.cache, _lock_key(member.id))
        await self._audit(member, ip, user_agent, "success")

        # Mint JWT pair. ``sub`` is the user_id for real-user members
        # (so main-app deps still resolve), else the member_id.
        sub = str(member.user_id) if member.user_id else str(member.id)

        password_version = await self._resolve_password_version(member)

        extra = {
            "tenant_id": str(member.tenant_id),
            "member_id": str(member.id),
            "member_auth_version": member.auth_version,
            "password_version": password_version,
            "ghost": True,
        }
        access = create_token(
            sub,
            minutes=settings.GHOST_JWT_EXPIRE_MINUTES,
            token_type="access",
            extra_payload=extra,
        )
        refresh = create_token(
            sub,
            minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
            token_type="refresh",
            extra_payload=extra,
        )
        return {
            "access_token": access,
            "refresh_token": refresh,
            "token": access,
            "tenant_id": str(member.tenant_id),
            "member_id": str(member.id),
            "user_id": str(member.user_id) if member.user_id else None,
        }

    async def _reject_inactive_member(
        self, member: TenantMember, ip: str, user_agent: str
    ) -> None:
        """Audit + raise for members that cannot attempt a PIN login."""
        if member.archived_at is not None:
            await self._audit(member, ip, user_agent, "archived")
            raise GhostLoginError("archived")

        if member.pin_disabled_at is not None:
            await self._audit(member, ip, user_agent, "locked")
            raise GhostLoginError("locked")

        if not member.pin_hash:
            await self._audit(member, ip, user_agent, "pin_required")
            raise GhostLoginError("pin_required")

    async def _enforce_rate_limit(
        self, member: TenantMember, ip: str, user_agent: str
    ) -> None:
        """Sliding window per (member_id, ip). 5 wrong / 15min → 429."""
        rl_count = await _sliding_window_count(
            self.cache,
            _rl_key(member.id, ip),
            int(RATE_LIMIT_WINDOW.total_seconds()),
        )
        if rl_count >= RATE_LIMIT_ATTEMPTS:
            await self._audit(member, ip, user_agent, "rate_limited")
            raise GhostLoginError("rate_limited")

    async def _verify_pin(
        self, member: TenantMember, pin: str, ip: str, user_agent: str
    ) -> None:
        """Constant-time bcrypt verify + lockout bookkeeping on failure."""
        try:
            ok = bcrypt.checkpw(pin.encode("utf-8"), member.pin_hash.encode("utf-8"))
        except (ValueError, TypeError):
            ok = False

        if not ok:
            await _sliding_window_append(
                self.cache,
                _rl_key(member.id, ip),
                int(RATE_LIMIT_WINDOW.total_seconds()),
            )
            lockout_count = await _sliding_window_append(
                self.cache,
                _lock_key(member.id),
                int(LOCKOUT_WINDOW.total_seconds()),
            )
            if lockout_count >= LOCKOUT_ATTEMPTS:
                member.pin_disabled_at = now_naive_utc()
                await self.db.flush()
                await self._audit(member, ip, user_agent, "locked")
                raise GhostLoginError("locked")
            await self._audit(member, ip, user_agent, "invalid_pin")
            raise GhostLoginError("invalid_pin")

    async def _check_share_token(
        self, member: TenantMember, share_token: str, ip: str, user_agent: str
    ) -> None:
        """The share token is the tenant's public door.

        It is checked after the PIN so a wrong token cannot be used to
        probe which member ids exist — a caller without the right PIN
        only ever sees ``invalid_pin``.
        """
        if not await self._share_token_matches(member, share_token):
            await self._audit(member, ip, user_agent, "invalid_share_token")
            raise GhostLoginError("invalid_share_token")

    async def _resolve_password_version(self, member: TenantMember) -> int:
        """For real-user members, fetch the linked User's password_version
        so ``get_current_user`` / ``get_member_or_user`` can verify the
        claim. Without this, the dep defaults ``password_version`` to 0
        and a user who changed their password (bumping the version)
        would have their ghost-JWT silently rejected on every request.
        """
        password_version = 0
        if member.user_id:
            from courtpay.models.user import User

            user_repo = SQLAlchemyRepository(User, self.db)
            linked_user = await user_repo.get_by_id(member.user_id)
            if linked_user is not None:
                password_version = linked_user.password_version or 0
        return password_version

    async def _share_token_matches(
        self, member: TenantMember, share_token: str
    ) -> bool:
        """Check the caller's share token against the member's tenant.

        A tenant without a share token has no public door, so PIN login is
        refused for it too.
        """
        from courtpay.models.tenant import Tenant

        tenant = await SQLAlchemyRepository(Tenant, self.db).get_by_id(member.tenant_id)
        if tenant is None or not tenant.share_token:
            return False
        # The column is a UUID; the caller sends the UUID as a string.
        return str(tenant.share_token) == str(share_token)

    async def _audit(
        self,
        member: TenantMember,
        ip: str,
        user_agent: str,
        outcome: str,
    ) -> None:
        """Best-effort audit row tied to the member's tenant.

        The member row is the anchor; for the (rare) case where the
        member can't be resolved at all we skip the audit to avoid
        violating the tenant_id FK on Postgres.
        """
        try:
            await log_activity(
                session=self.db,
                tenant_id=member.tenant_id,
                member_id=member.id,
                action="ghost_login",
                entity_type="member",
                entity_id=member.id,
                changes={
                    "outcome": outcome,
                    "ip": ip,
                    "user_agent": user_agent,
                },
            )
        except Exception:
            pass


# Re-export for tests + dep callers.
__all__ = [
    "GhostLoginError",
    "GhostLoginService",
    "RATE_LIMIT_ATTEMPTS",
    "LOCKOUT_ATTEMPTS",
    "verify_member_auth_version",
]
