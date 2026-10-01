"""Ghost (share-portal) member service.

Read/write operations for the public-facing share portal: list
members, verify PIN, set initial PIN, change PIN. The router keeps
auth, rate-limiting, and token-mint concerns.
"""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.shared.repository import SQLAlchemyRepository
from app.utils.phone import normalize_or_none


class GhostError(Exception):
    """Domain error from GhostService. Router maps to HTTP."""


class GhostNotFoundError(GhostError):
    """Member or tenant not found."""


class GhostAuthError(GhostError):
    """PIN or share-token mismatch."""


class GhostStateError(GhostError):
    """Operation not allowed in current state (e.g. PIN already set)."""


class GhostService:
    """Public-portal member operations."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = SQLAlchemyRepository(TenantMember, session)

    async def list_public_members(self, tenant_id: uuid.UUID) -> list[TenantMember]:
        stmt = select(TenantMember).where(TenantMember.tenant_id == tenant_id)
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_member(self, member_id: uuid.UUID) -> TenantMember:
        member = await self.repo.get_by_id(member_id)
        if member is None:
            raise GhostNotFoundError(f"member {member_id} not found")
        return member

    async def verify_pin(self, member_id: uuid.UUID, pin: str) -> TenantMember:
        member = await self.get_member(member_id)
        if not member.pin:
            raise GhostStateError(
                "PIN not set. Please use the verification flow to set your PIN."
            )
        if member.pin != pin:
            raise GhostAuthError("Invalid PIN")
        return member

    async def set_initial_pin(
        self, member_id: uuid.UUID, phone: str, pin: str
    ) -> TenantMember:
        member = await self.get_member(member_id)
        if member.pin:
            raise GhostStateError("PIN already set")
        if not member.phone or member.phone.strip() != phone.strip():
            raise GhostAuthError("Phone number does not match registered member")
        member.pin = pin
        await self.session.flush()
        return member

    async def change_pin(
        self,
        member_id: uuid.UUID,
        tenant_id: uuid.UUID,
        share_token: uuid.UUID,
        old_pin: str,
        new_pin: str,
    ) -> TenantMember:
        tenant_stmt = select(Tenant).where(
            Tenant.id == tenant_id,
            Tenant.share_token == share_token,
        )
        tenant = (await self.session.execute(tenant_stmt)).scalar_one_or_none()
        if tenant is None:
            raise GhostAuthError("Invalid or missing share token")
        member = await self.repo.get_by_id(member_id)
        if member is None or member.tenant_id != tenant_id:
            raise GhostNotFoundError("Member not found")
        if not member.pin or member.pin != old_pin:
            raise GhostAuthError("Invalid current PIN")
        member.pin = new_pin
        await self.session.flush()
        return member

    async def find_ghost_matches(self, phone: str) -> list[dict]:
        """Return members across tenants whose phone matches.

        A ghost is a TenantMember whose `user_id` is NULL — i.e. a member
        created via PIN flow with no linked app account. Used by the
        preview-link endpoint so a member sees ghost-status pages they could
        link back into once they sign up.

        Linked members (already paired with a User) are also returned so the
        share-portal can show "you already have an account, log in" instead
        of looping the user back through register. ``is_linked`` distinguishes
        them.
        """
        normalized = normalize_or_none(phone)
        if normalized is None:
            return []

        # Legacy rows store raw ``0912345678``; canonical rows store
        # ``+84912345678``. Match either form so the user always finds
        # their row.
        trimmed = phone.strip()
        phone_clauses = [TenantMember.phone == normalized]
        if trimmed and trimmed != normalized:
            phone_clauses.append(TenantMember.phone == trimmed)

        stmt = (
            select(TenantMember, Tenant)
            .join(Tenant, Tenant.id == TenantMember.tenant_id)
            .where(or_(*phone_clauses))
            .where(TenantMember.archived_at.is_(None))
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "tenant_id": str(member.tenant_id),
                "tenant_name": tenant.name,
                "member_id": str(member.id),
                "name": member.name,
                "ghost_for": member.phone,
                "is_linked": member.user_id is not None,
            }
            for member, tenant in rows
        ]
