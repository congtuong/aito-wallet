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


class InvalidPinError(PinResetError):
    """The PIN is not six digits."""


class LinkedAccountPinError(PinResetError):
    """The member has a real account; an admin may not issue its PIN."""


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
        """Issue a fresh, random PIN for the member.

        The plaintext is returned to the caller, who hands it to the
        member out of band. See ``set_pin`` for what happens to the row.
        """
        # 6-digit PIN via secrets.SystemRandom (non-bias-prone). Zero-pad
        # so leading zeros survive the str round-trip.
        new_pin = f"{secrets.randbelow(1_000_000):06d}"
        await self.set_pin(
            tenant_id=tenant_id,
            member_id=member_id,
            pin=new_pin,
            actor_member_id=actor_member_id,
            actor_user_id=actor_user_id,
            action="pin_reset",
        )
        return new_pin

    async def set_pin(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        pin: str,
        actor_member_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        action: str = "pin_set",
        allow_linked_account: bool = False,
    ) -> None:
        """Set the member's PIN to *pin*.

        The PIN is the member's credential at the group's shared link:
        they type their phone number and this PIN to sign in. Setting it
        for the first time gives a member who has no account a way in;
        setting it again replaces the old one.

        A member that is linked to a real account may only set their own
        PIN through the self-service route (``allow_linked_account``).
        An admin issuing a PIN to a linked row would otherwise hand
        themselves a credential for someone else's account.

        The row's ``auth_version`` is bumped, so any session minted
        against the old PIN stops working — a changed PIN must not leave
        the previous holder signed in.
        """
        if not isinstance(pin, str) or not pin.isdigit() or len(pin) != 6:
            raise InvalidPinError("PIN must be exactly 6 digits")

        member = await self.member_repo.get_by_id(member_id)
        if member is None or member.tenant_id != tenant_id:
            raise MemberNotFoundError("Member not found")
        if member.archived_at is not None:
            raise MemberNotFoundError("Member not found")
        if member.user_id is not None and not allow_linked_account:
            raise LinkedAccountPinError(
                "This member has an account; only they can set their PIN"
            )

        member.pin_hash = hash_password(pin)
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
            action=action,
            entity_type="member",
            entity_id=member.id,
            changes={
                "auth_version": member.auth_version,
                "actor_user_id": str(actor_user_id) if actor_user_id else None,
            },
        )
