"""Anonymous join helpers used by the QR wizard.

Three responsibilities live here:

1. :meth:`JoinService.check_phone` — cross-tenant ghost lookup. Returns
   every active, non-promoted ghost that matches the normalized phone.
2. :meth:`JoinService.verify_pin` — guard a single ghost's PIN. Defense
   in depth for the join path (mirrors ``GhostPortalLimiter`` semantics).
3. :meth:`JoinService.claim` — create the ``User`` row and link the
   chosen ghost. Caller mints tokens via ``AuthService.login``.
"""
from __future__ import annotations

import secrets
import uuid

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.password import hash_password
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.shared.repository import SQLAlchemyRepository
from app.utils.phone import normalize_or_none


class JoinService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def check_phone(
        self,
        tenant_id: uuid.UUID,
        raw_phone: str,
    ) -> list[dict]:
        """Look up active ghost members matching ``raw_phone``.

        Returns a list of dicts shaped like :class:`JoinGhostMatch`.
        Cross-tenant: we surface every tenant that has an active ghost
        with this phone. The caller picks one.
        """
        normalized = normalize_or_none(raw_phone)
        if normalized is None:
            return []

        # Some legacy tenants store phones in raw (``0912345678``) form even
        # though the canonical store is E.164. Match either form so users
        # who type their real phone still find their ghost record.
        trimmed = raw_phone.strip()
        phone_clauses = [TenantMember.phone == normalized]
        if trimmed and trimmed != normalized:
            phone_clauses.append(TenantMember.phone == trimmed)

        stmt = (
            select(TenantMember, Tenant.name)
            .join(Tenant, TenantMember.tenant_id == Tenant.id)
            .where(
                or_(*phone_clauses),
                TenantMember.archived_at.is_(None),
            )
        )

        rows = (await self.db.execute(stmt)).all()
        # ``tenant_id`` is the share-token gate; the lookup itself is
        # cross-tenant so the wizard can show a tenant picker.
        del tenant_id
        return [
            {
                "member_id": member.id,
                "name": member.name,
                "tenant_id": member.tenant_id,
                "tenant_name": tenant_name,
                "has_pin": member.has_pin,
                # ``is_linked`` lets the wizard distinguish ghost records
                # (unlinked — onboarding flow) from members that already
                # have a user account (routed to login). The share_token
                # gate already limits who can run this query.
                "is_linked": member.user_id is not None,
            }
            for member, tenant_name in rows
        ]

    async def _load_ghost(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
    ) -> TenantMember:
        stmt = select(TenantMember).where(
            TenantMember.id == member_id,
            TenantMember.tenant_id == tenant_id,
            TenantMember.user_id.is_(None),
            TenantMember.archived_at.is_(None),
        )
        member = (await self.db.execute(stmt)).scalar_one_or_none()
        if member is None:
            raise LookupError("Ghost not found")
        return member

    async def verify_pin(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        pin: str,
    ) -> bool:
        """Validate a ghost's PIN.

        Raises ``LookupError`` for missing/wrong-tenant/already-claimed
        ghosts, ``ValueError("PIN not set")`` when the ghost has no PIN.
        """
        member = await self._load_ghost(tenant_id, member_id)
        if not member.has_pin:
            raise ValueError("PIN not set")
        if member.pin != pin:
            return False
        return True

    async def claim(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        email: str,
        password: str,
        name: str,
        pin: str | None,
    ) -> tuple[User, TenantMember]:
        """Create the User and link the matching ghost.

        Raises:
            LookupError: ghost missing/claimed/archived/cross-tenant.
            ValueError("Email already registered"): email conflict.
            ValueError("Invalid PIN"): PIN required and missing/wrong.
        """
        member = await self._load_ghost(tenant_id, member_id)

        if member.has_pin:
            if not pin or pin != member.pin:
                raise ValueError("Invalid PIN")

        user_repo = SQLAlchemyRepository(User, self.db)
        existing = await user_repo.get_all(email=email)
        if existing:
            raise ValueError("Email already registered")

        try:
            user = await user_repo.create(
                email=email,
                password_hash=hash_password(password),
                name=name,
                phone=member.phone,
                webhook_secret=secrets.token_urlsafe(24),
            )
        except IntegrityError as exc:
            # Concurrent registration race — same email just landed.
            if "users.email" in str(exc).lower() or "unique" in str(exc).lower():
                raise ValueError("Email already registered") from exc
            raise

        member.user_id = user.id
        member.name = name
        await self.db.flush()
        return user, member