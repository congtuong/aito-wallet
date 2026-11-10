"""Ghost-portal login service: rate limit + lockout + audit + JWT.

A "ghost" member (``TenantMember.user_id IS NULL``) authenticates with a
6-digit PIN. The same endpoint accepts linked real-user members as an
alternate auth — the JWT then carries ``sub=user_id`` so main-app
endpoints (``/t/new``, ``/api/tenants``) keep working.

Security model:

- 5 wrong PINs / 15 min per ``(member_id, ip)`` → 429.
- 10 wrong PINs / 24 h per ``member_id`` → ``pin_disabled_at`` set, 423.
- 20 wrong PINs / 15 min per ``(tenant_id, ip)`` → 429. This is the
  **tenant-wide** bound: the group shares one link, so without it an
  attacker holding that link could sweep the group's members, each with its
  own fresh 5-try budget. It is checked *before* the per-member window,
  because it is the outer bound. It is deliberately **not** reset by a
  successful login — otherwise an attacker with one member's PIN could
  clear the budget at will and keep guessing the others.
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
import math
import time
import uuid
from dataclasses import dataclass
from datetime import timedelta

import bcrypt
import jwt
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import create_token
from courtpay.config import settings
from courtpay.models.tenant import Tenant, share_token_clauses
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cache.service import CacheService, InMemoryCacheService
from courtpay.shared.activity import log_activity
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.time import now_naive_utc
from courtpay.utils.email import normalize_email
from courtpay.utils.phone import normalize_or_none

RATE_LIMIT_ATTEMPTS = 5
RATE_LIMIT_WINDOW = timedelta(minutes=15)
LOCKOUT_ATTEMPTS = 10
LOCKOUT_WINDOW = timedelta(hours=24)
# The tenant-wide bound on wrong PINs. It exists because the group shares
# ONE link: without it, the per-member window would let an attacker try
# 5 PINs on every member of the group, unbounded by the group's size.
TENANT_RATE_LIMIT_ATTEMPTS = 20
TENANT_RATE_LIMIT_WINDOW = timedelta(minutes=15)


class GhostLoginError(Exception):
    """Discriminated error so the route layer picks the right code.

    ``retry_after`` is set for rate-limited attempts: the number of seconds
    until the oldest attempt leaves the window and a new attempt is allowed.
    The route maps it to a ``Retry-After`` header.
    """

    def __init__(self, code: str, retry_after: int | None = None):
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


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


def _tenant_rl_key(tenant_id: uuid.UUID, ip: str) -> str:
    """The tenant-wide guess budget for one client.

    The group shares one portal link, so the per-member window alone would
    let a caller try five PINs on *every* member of the group. This is the
    outer bound.
    """
    return f"ghost:rl:tenant:{tenant_id}:{ip}"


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


async def _window_state(
    cache: CacheService,
    key: str,
    window_seconds: int,
) -> tuple[int, int]:
    """Prune the window and return ``(count, retry_after_seconds)``.

    ``retry_after_seconds`` is how long until the oldest attempt expires and
    the caller may try again. It is 1..window so a 429 always carries a
    usable ``Retry-After`` value.
    """
    now = time.monotonic()
    cutoff = now - window_seconds
    times = await _load_window_times(cache, key)
    pruned = [t for t in times if t > cutoff]
    # Best-effort prune write-back; the cache may be in-memory and not
    # share state, but prod Redis is single-process here.
    await cache.set(key, json.dumps(pruned), expire=window_seconds)
    if not pruned:
        return 0, window_seconds
    remaining = math.ceil(window_seconds - (now - min(pruned)))
    return len(pruned), max(1, min(window_seconds, remaining))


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
        pin: str,
        ip: str,
        user_agent: str,
        phone: str | None = None,
        email: str | None = None,
        member_id: uuid.UUID | None = None,
    ) -> dict:
        member = await self._resolve_member(
            share_token=share_token,
            phone=phone,
            email=email,
            member_id=member_id,
        )
        if member is None:
            # Caller-supplied identifier that doesn't resolve — skip the
            # audit row (no tenant anchor). Surface the same code so the
            # rate-limiter can't be used to fingerprint valid member ids.
            raise GhostLoginError("invalid_pin")

        await self._reject_inactive_member(member, ip, user_agent)
        await self._enforce_tenant_rate_limit(member, ip, user_agent)
        await self._enforce_rate_limit(member, ip, user_agent)
        await self._verify_pin(member, pin, ip, user_agent)
        await self._check_share_token(member, share_token, ip, user_agent)

        # Success resets this member's own sliding window and lockout. It
        # deliberately does NOT reset the tenant-wide window: that one is
        # the group's budget, and clearing it on any success would let
        # someone holding one member's PIN keep sweeping the rest.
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
            # What the portal needs to take the member into account
            # creation: the phone/email the account must carry, so the ghost
            # row is linked to it, and the name to prefill.
            "member_name": member.name,
            "member_phone": member.phone,
            "member_email": member.email,
        }

    async def _resolve_member(
        self,
        *,
        share_token: str,
        phone: str | None,
        email: str | None,
        member_id: uuid.UUID | None,
    ) -> TenantMember | None:
        """Find the member a sign-in attempt refers to.

        Two identifiers, two resolution paths:

        - **``phone``** — the group's shared link. The member types the
          number they gave the group; the admin reads it off the member
          list. It is resolved *inside the tenant the share token names*,
          so a wrong token resolves no member at all and costs the
          caller nothing.
        - **``email``** — the alternate identifier for a phone-less
          ghost. It is resolved inside the share token's tenant, like the
          phone.
        - **``member_id``** — a legacy per-member link, still in group
          chats. It resolves globally, and the share token is checked
          afterwards (after the PIN, so a wrong token cannot be used to
          probe which member ids exist).

        The phone is matched the way it is stored: canonical E.164. The
        member types ``0912345678``, the row holds ``+84912345678``, so
        both the normalised form and the raw form are tried — the same
        pair of forms ``_assert_phone_available`` compares.

        Returns ``None`` when the identifier does not resolve — the caller
        turns that into ``invalid_pin``, the same code a wrong PIN gets,
        so neither space can be enumerated by error type.
        """
        if phone:
            tenant = await self._tenant_by_share_token(share_token)
            if tenant is None:
                return None
            normalized = normalize_or_none(phone)
            trimmed = phone.strip()
            clauses = [TenantMember.phone == normalized]
            if trimmed and trimmed != normalized:
                clauses.append(TenantMember.phone == trimmed)
            result = await self.db.execute(
                select(TenantMember).where(
                    TenantMember.tenant_id == tenant.id,
                    TenantMember.archived_at.is_(None),
                    or_(*clauses),
                )
            )
            return result.scalars().first()

        if email:
            tenant = await self._tenant_by_share_token(share_token)
            normalized = normalize_email(email)
            if tenant is None or not normalized:
                return None
            result = await self.db.execute(
                select(TenantMember).where(
                    TenantMember.tenant_id == tenant.id,
                    TenantMember.archived_at.is_(None),
                    func.lower(TenantMember.email) == normalized,
                )
            )
            return result.scalars().first()

        if member_id is not None:
            return await self.member_repo.get_by_id(member_id)

        return None

    async def _tenant_by_share_token(self, share_token: str) -> Tenant | None:
        """The tenant a share token names, if any."""
        clauses = share_token_clauses(share_token)
        if not clauses:
            return None
        result = await self.db.execute(select(Tenant).where(or_(*clauses)))
        return result.scalar_one_or_none()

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

    async def _enforce_tenant_rate_limit(
        self, member: TenantMember, ip: str, user_agent: str
    ) -> None:
        """Sliding window per (tenant_id, ip). 20 wrong / 15min → 429.

        This is the group's own budget. It is checked before the
        per-member window because it is the outer bound: with one shared
        link, the per-member window alone would let a caller try five PINs
        on every member of the group, and nothing would stop the sweep
        except the size of the group.
        """
        tenant_count, retry_after = await _window_state(
            self.cache,
            _tenant_rl_key(member.tenant_id, ip),
            int(TENANT_RATE_LIMIT_WINDOW.total_seconds()),
        )
        if tenant_count >= TENANT_RATE_LIMIT_ATTEMPTS:
            await self._audit(member, ip, user_agent, "rate_limited")
            raise GhostLoginError("rate_limited", retry_after=retry_after)

    async def _enforce_rate_limit(
        self, member: TenantMember, ip: str, user_agent: str
    ) -> None:
        """Sliding window per (member_id, ip). 5 wrong / 15min → 429."""
        rl_count, retry_after = await _window_state(
            self.cache,
            _rl_key(member.id, ip),
            int(RATE_LIMIT_WINDOW.total_seconds()),
        )
        if rl_count >= RATE_LIMIT_ATTEMPTS:
            await self._audit(member, ip, user_agent, "rate_limited")
            raise GhostLoginError("rate_limited", retry_after=retry_after)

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
            # The group's budget moves too — this is the attempt that the
            # tenant-wide window counts.
            await _sliding_window_append(
                self.cache,
                _tenant_rl_key(member.tenant_id, ip),
                int(TENANT_RATE_LIMIT_WINDOW.total_seconds()),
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
    "LOCKOUT_ATTEMPTS",
    "RATE_LIMIT_ATTEMPTS",
    "GhostLoginError",
    "GhostLoginService",
    "verify_member_auth_version",
]
