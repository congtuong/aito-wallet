from __future__ import annotations

import uuid
from datetime import datetime
from typing import List

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_member import TenantMember
from app.shared.activity import log_activity
from app.shared.repository import SQLAlchemyRepository
from app.utils.phone import normalize_or_none


class MemberService:
    def __init__(
        self,
        db: AsyncSession,
        member_repo: SQLAlchemyRepository | None = None,
    ):
        self.db = db
        self.member_repo = member_repo or SQLAlchemyRepository(TenantMember, db)

    async def add(
        self,
        tenant_id: uuid.UUID,
        name: str,
        phone: str | None = None,
        role: str = "member",
    ) -> TenantMember:
        """Add a new member to a tenant. If no user_id provided, creates a ghost member."""
        # Check for duplicate phone within the tenant. Stored phones are
        # canonical E.164 (model validator); compare against both forms so a
        # caller passing raw ``0912345678`` still hits the duplicate guard.
        if phone:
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

        return await self.member_repo.create(
            tenant_id=tenant_id,
            user_id=None,  # Ghost member
            name=name,
            phone=phone,
            balance=0,
            role=role,
        )

    async def list(
        self,
        tenant_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        q: str | None = None,
        role: str | None = None,
        is_ghost: bool | None = None,
        archived: bool | None = None,
    ) -> tuple[List[TenantMember], int]:
        """List members of a tenant. Excludes archived by default; pass
        ``archived=True`` to include them or ``archived=False`` to keep the
        default exclusion explicit.

        Optional fuzzy filters:
        - ``q`` matches name OR phone via case-insensitive substring
        - ``role`` exact-match on role
        - ``is_ghost`` filters ghost members (``True``) or linked (``False``)
        """
        stmt = select(TenantMember).where(TenantMember.tenant_id == tenant_id)

        if archived is None or archived is False:
            stmt = stmt.where(TenantMember.archived_at.is_(None))
        else:
            stmt = stmt.where(TenantMember.archived_at.is_not(None))

        if role is not None:
            stmt = stmt.where(TenantMember.role == role)

        if is_ghost is True:
            stmt = stmt.where(TenantMember.user_id.is_(None))
        elif is_ghost is False:
            stmt = stmt.where(TenantMember.user_id.is_not(None))

        if q:
            pattern = f"%{q}%"
            # Stored phones are canonical E.164, so a raw ``0912`` query
            # would miss the stored ``+84912345678``. Search the raw form,
            # the E.164-normalized form, and a digit-stripped local form
            # (drop leading 0) so users can still find a member by typing
            # a familiar local fragment.
            phone_patterns = [TenantMember.phone.ilike(pattern)]
            if q.isdigit():
                e164_q = normalize_or_none(q)
                if e164_q and e164_q != q:
                    phone_patterns.append(
                        TenantMember.phone.ilike(f"%{e164_q}%")
                    )
                if q.startswith("0") and len(q) > 1:
                    phone_patterns.append(
                        TenantMember.phone.ilike(f"%{q[1:]}%")
                    )
            stmt = stmt.where(
                or_(
                    TenantMember.name.ilike(pattern),
                    *phone_patterns,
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

        member.archived_at = datetime.now()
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

    async def auto_link_ghost(
        self, user_id: uuid.UUID, phone: str, user_name: str
    ) -> None:
        """Link ghost members with matching phone to a newly registered user."""

        normalized = normalize_or_none(phone)
        if normalized is None:
            return
        trimmed = phone.strip()
        phone_clauses = [TenantMember.phone == normalized]
        if trimmed and trimmed != normalized:
            phone_clauses.append(TenantMember.phone == trimmed)
        stmt = select(TenantMember).where(
            or_(*phone_clauses),
            TenantMember.user_id.is_(None),
        )
        result = await self.db.execute(stmt)
        ghost_members = result.scalars().all()

        for ghost in ghost_members:
            ghost.user_id = user_id
            ghost.name = user_name
            await self.db.flush()

    async def _get_member_for_tenant(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> TenantMember | None:
        stmt = select(TenantMember).where(
            TenantMember.id == member_id,
            TenantMember.tenant_id == tenant_id,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()