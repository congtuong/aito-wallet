from __future__ import annotations

import uuid
from typing import List

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.shared.activity import log_activity
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.time import now_naive_utc
from courtpay.utils.phone import normalize_or_none


class AmbiguousMemberError(ValueError):
    """Raised when an exact-name lookup matches more than one member.

    Carries the candidate ids so the caller can tell the user which
    member they meant instead of silently acting on the first hit.
    """

    def __init__(self, message: str, candidates: list[uuid.UUID] | None = None):
        super().__init__(message)
        self.candidates = candidates or []


def _parse_member_uuid(identifier: str) -> uuid.UUID | None:
    """Parse ``identifier`` as a UUID, or return ``None`` when it is not one."""
    try:
        return uuid.UUID(identifier)
    except ValueError:
        return None


def _raise_if_ambiguous(matches: list[TenantMember], identifier: str) -> None:
    """Raise ``AmbiguousMemberError`` when an exact-name lookup is ambiguous."""
    if len(matches) > 1:
        names = ", ".join(sorted(str(m.id) for m in matches))
        raise AmbiguousMemberError(
            f"Multiple members named '{identifier}': {names}",
            candidates=[m.id for m in matches],
        )


def _archived_filter(archived: bool | None):
    """Return the ``archived_at`` filter clause for the given scope."""
    if archived is None or archived is False:
        return TenantMember.archived_at.is_(None)
    return TenantMember.archived_at.is_not(None)


def _phone_search_patterns(q: str) -> list:
    """Build the phone ``ilike`` patterns used by the fuzzy member search.

    Stored phones are canonical E.164, so a raw ``0912`` query would miss the
    stored ``+84912345678``. Search the raw form, the E.164-normalized form,
    and a digit-stripped local form (drop leading 0) so users can still find
    a member by typing a familiar local fragment.
    """
    pattern = f"%{q}%"
    phone_patterns = [TenantMember.phone.ilike(pattern)]
    if q.isdigit():
        phone_patterns.extend(_extra_digit_phone_patterns(q))
    return phone_patterns


def _extra_digit_phone_patterns(q: str) -> list:
    """Extra phone ``ilike`` patterns for an all-digit search term."""
    extra: list = []
    e164_q = normalize_or_none(q)
    if e164_q and e164_q != q:
        extra.append(TenantMember.phone.ilike(f"%{e164_q}%"))
    if q.startswith("0") and len(q) > 1:
        extra.append(TenantMember.phone.ilike(f"%{q[1:]}%"))
    return extra


class MemberService:
    def __init__(
        self,
        db: AsyncSession,
        member_repo: SQLAlchemyRepository | None = None,
    ):
        self.db = db
        self.member_repo = member_repo or SQLAlchemyRepository(TenantMember, db)

    async def create(
        self,
        tenant_id: uuid.UUID,
        name: str,
        phone: str | None = None,
        role: str = "member",
        user_id: uuid.UUID | None = None,
        actor_member_id: uuid.UUID | None = None,
    ) -> TenantMember:
        """Create a member row and log the creation.

        ``user_id`` links the row to an existing account. Without it the
        member is a *ghost*: it authenticates with a PIN instead of a
        password, and the caller issues that PIN separately (see
        ``app.services.auth.pin_reset``).
        """
        if user_id is not None:
            await self._assert_user_link_available(tenant_id, user_id)

        # Check for duplicate phone within the tenant. Stored phones are
        # canonical E.164 (model validator); compare against both forms so a
        # caller passing raw ``0912345678`` still hits the duplicate guard.
        if phone:
            await self._assert_phone_available(tenant_id, phone)

        member = await self.member_repo.create(
            tenant_id=tenant_id,
            user_id=user_id,
            name=name,
            phone=phone,
            balance=0,
            role=role,
        )

        await log_activity(
            session=self.db,
            tenant_id=tenant_id,
            member_id=actor_member_id,
            action="created",
            entity_type="member",
            entity_id=member.id,
            changes={"role": role, "ghost": user_id is None},
        )
        return member

    async def _assert_user_link_available(
        self, tenant_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        """Reject a ``user_id`` that is missing or already linked."""
        user = await self.db.get(User, user_id)
        if user is None:
            raise ValueError("User not found")
        existing_link = await self.db.execute(
            select(TenantMember.id).where(
                TenantMember.tenant_id == tenant_id,
                TenantMember.user_id == user_id,
                TenantMember.archived_at.is_(None),
            )
        )
        if existing_link.scalar_one_or_none() is not None:
            raise ValueError("User is already a member of this tenant")

    async def _assert_phone_available(self, tenant_id: uuid.UUID, phone: str) -> None:
        """Reject a phone already used by an active member of the tenant.

        Stored phones are canonical E.164 (model validator); compare against
        both forms so a caller passing raw ``0912345678`` still hits the
        duplicate guard.
        """
        normalized = normalize_or_none(phone)
        trimmed = phone.strip()
        phone_clauses = [TenantMember.phone == normalized]
        if trimmed and trimmed != normalized:
            phone_clauses.append(TenantMember.phone == trimmed)
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant_id,
            or_(*phone_clauses),
            TenantMember.archived_at.is_(None),
        )
        result = await self.db.execute(stmt)
        existing = result.scalars().first()
        if existing:
            raise ValueError("Phone number already registered")

    async def resolve(
        self,
        tenant_id: uuid.UUID,
        identifier: str,
    ) -> TenantMember:
        """Resolve one member from an exact name (or an explicit id).

        Archived members are excluded — an archived row is no longer a
        participant, so resolving one would resurrect it by accident.
        Names are matched exactly (case-sensitive) so two members sharing
        a name are reported as ambiguous rather than silently picking one.
        """
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.archived_at.is_(None),
        )
        member_uuid = _parse_member_uuid(identifier)

        if member_uuid is not None:
            stmt = stmt.where(TenantMember.id == member_uuid)
        else:
            stmt = stmt.where(TenantMember.name == identifier)

        result = await self.db.execute(stmt)
        matches = list(result.scalars().all())
        if not matches:
            raise ValueError(f"Member '{identifier}' not found")
        _raise_if_ambiguous(matches, identifier)
        return matches[0]

    async def list(
        self,
        tenant_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        q: str | None = None,
        role: str | None = None,
        archived: bool | None = None,
    ) -> tuple[List[TenantMember], int]:
        """List members of a tenant. Excludes archived by default; pass
        ``archived=True`` to include them or ``archived=False`` to keep the
        default exclusion explicit.

        Optional fuzzy filters:
        - ``q`` matches name OR phone via case-insensitive substring
        - ``role`` exact-match on role
        """
        stmt = select(TenantMember).where(TenantMember.tenant_id == tenant_id)

        stmt = stmt.where(_archived_filter(archived))

        if role is not None:
            stmt = stmt.where(TenantMember.role == role)

        if q:
            pattern = f"%{q}%"
            stmt = stmt.where(
                or_(
                    TenantMember.name.ilike(pattern),
                    *_phone_search_patterns(q),
                )
            )

        stmt = stmt.order_by(TenantMember.name.asc())
        return await self.member_repo.get_paginated(
            stmt=stmt, page=page, page_size=page_size
        )

    async def list_archived(
        self,
        tenant_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        q: str | None = None,
        role: str | None = None,
    ) -> tuple[List[TenantMember], int]:
        """List archived (soft-deleted) members. Same filters as ``list``
        except the archived scope is fixed."""
        return await self.list(
            tenant_id,
            page=page,
            page_size=page_size,
            q=q,
            role=role,
            archived=True,
        )

    async def update(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        **kwargs,
    ) -> TenantMember:
        """Update a member's details."""
        member = await self._get_member_for_tenant(tenant_id, member_id)
        if member is None:
            raise ValueError("Member not found")

        for key, value in kwargs.items():
            setattr(member, key, value)

        await self.db.flush()
        return member

    async def remove(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        actor_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> None:
        """Soft-delete (archive) a member. Sets ``archived_at`` + writes
        an ``archived`` activity log entry. Hard delete is no longer
        supported; the FKs are SET NULL so transfers/events referencing
        the member are preserved with a null pointer."""
        member = await self._get_member_for_tenant(tenant_id, member_id)
        if member is None:
            raise ValueError("Member not found")

        member.archived_at = now_naive_utc()
        member.archived_reason = reason
        await self.db.flush()

        await log_activity(
            session=self.db,
            tenant_id=tenant_id,
            member_id=actor_id,
            action="archived",
            entity_type="member",
            entity_id=member.id,
            changes={"reason": reason} if reason else None,
        )

    async def restore(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        actor_id: uuid.UUID | None = None,
    ) -> TenantMember:
        """Restore a soft-archived member. Refuses if a non-archived
        sibling already owns the same phone number."""
        member = await self._get_member_for_tenant(tenant_id, member_id)
        if member is None:
            raise ValueError("Member not found")
        if member.archived_at is None:
            return member

        if member.phone:
            stmt = select(TenantMember).where(
                TenantMember.tenant_id == tenant_id,
                TenantMember.phone == member.phone,
                TenantMember.id != member.id,
                TenantMember.archived_at.is_(None),
            )
            result = await self.db.execute(stmt)
            collision = result.scalars().first()
            if collision is not None:
                raise ValueError(
                    f"Phone {member.phone} is already used by another "
                    f"active member; rename before restoring."
                )

        member.archived_at = None
        member.archived_reason = None
        await self.db.flush()

        await log_activity(
            session=self.db,
            tenant_id=tenant_id,
            member_id=actor_id,
            action="restored",
            entity_type="member",
            entity_id=member.id,
        )
        return member

    async def _get_member_for_tenant(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> TenantMember | None:
        stmt = select(TenantMember).where(
            TenantMember.id == member_id,
            TenantMember.tenant_id == tenant_id,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
