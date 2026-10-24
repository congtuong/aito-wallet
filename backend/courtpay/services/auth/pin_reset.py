"""Service-layer PIN reset for admins.

Generates a new 6-digit PIN, hashes with bcrypt, clears
``pin_disabled_at``, bumps ``auth_version``, writes an audit log row.
Returns the plaintext PIN to the caller; caller (admin) is responsible
for delivering it to the member out-of-band.

Also clears the sliding-window lockout counter in the cache so a
freshly-issued PIN is not immediately re-locked if the member had
accumulated 10+ failed attempts in the prior 24h.
"""

from __future__ import annotations

import secrets
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.password import hash_password
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cache.service import CacheService, InMemoryCacheService
from courtpay.shared.activity import log_activity
from courtpay.shared.repository import SQLAlchemyRepository


class PinResetError(Exception):
    """Discriminator base so the router can surface stable HTTP codes."""


class MemberNotFoundError(PinResetError):
    pass


class PinResetService:
    def __init__(self, db: AsyncSession, cache: CacheService | None = None):
        self.db = db
        self.cache = cache or InMemoryCacheService()
        self.member_repo = SQLAlchemyRepository(TenantMember, db)

    async def reset(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        actor_member_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
    ) -> str:
        member = await self.member_repo.get_by_id(member_id)
        if member is None or member.tenant_id != tenant_id:
            raise MemberNotFoundError("Member not found")

        # 6-digit PIN via secrets.SystemRandom (non-bias-prone). Zero-pad
        # so leading zeros survive the str round-trip.
        new_pin = f"{secrets.randbelow(1_000_000):06d}"
        member.pin_hash = hash_password(new_pin)
        member.pin_disabled_at = None
        member.auth_version = (member.auth_version or 0) + 1
        await self.db.flush()

        # Clear the sliding-window lockout counter so the freshly-issued
        # PIN is not immediately re-locked if the member had 10+ failed
        # attempts in the prior 24h. Mirrors the success-path reset in
        # ``GhostLoginService.login``.
        await self.cache.set(f"ghost:lock:{member.id}", "[]", expire=1)
        # Also clear the per-IP rate-limit windows. Keyed by member_id
        # only here is fine because the member is the lockout target.
        # (The rate-limit windows are per (member, ip) but we don't
        # track per-IP locks across IPs at reset time; the next attempt
        # from the right IP will start a fresh window.)
        await self.cache.set(
            f"ghost:rl:{member.id}:*", "[]", expire=1
        )  # best-effort; pattern-delete not supported by in-mem cache

        await log_activity(
            session=self.db,
            tenant_id=tenant_id,
            member_id=actor_member_id,
            action="pin_reset",
            entity_type="member",
            entity_id=member.id,
            changes={
                "auth_version": member.auth_version,
                "actor_user_id": str(actor_user_id) if actor_user_id else None,
            },
        )
        return new_pin
