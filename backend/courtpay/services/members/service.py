from __future__ import annotations

import uuid
from typing import List

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.members.merge import MemberMergeMixin
from courtpay.shared.activity import log_activity
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.time import now_naive_utc
from courtpay.utils.email import normalize_email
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


class MemberService(MemberMergeMixin):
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
        email: str | None = None,
        role: str = "member",
        actor_member_id: uuid.UUID | None = None,
        actor_role: str | None = None,
    ) -> TenantMember:
        """Create a ghost member row and log the creation.

        The row has no ``user_id``: it authenticates with a PIN issued
        separately (``app.services.auth.pin_reset``). Linking happens only
        when the person proves the same phone/email by registering, which
        merges the ghost into their own account.

        ``actor_role`` is the requesting admin's role. Creating an owner is
        an ownership grant, so it is held to the same rule as changing one:
        an admin could otherwise mint an owner ghost (and its PIN) and hold
        owner authority by proxy — including tenant deletion.
        """
        if actor_role is not None:
            self._assert_role_change_allowed(
                actor_role=actor_role,
                current_role=None,
                requested_role=role,
            )

        if not phone and not email:
            raise ValueError("Phone or email is required")

        # Check for duplicate phone within the tenant. Stored phones are
        # canonical E.164 (model validator); compare against both forms so a
        # caller passing raw ``0912345678`` still hits the duplicate guard.
        if phone:
            await self._assert_phone_available(tenant_id, phone)
        if email:
            await self._assert_email_available(tenant_id, email)

        member = await self.member_repo.create(
            tenant_id=tenant_id,
            user_id=None,
            name=name,
            phone=phone,
            email=email,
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
            changes={"role": role, "ghost": True, "email": email},
        )
        return member

    async def _assert_phone_available(
        self,
        tenant_id: uuid.UUID,
        phone: str,
        exclude_member_id: uuid.UUID | None = None,
    ) -> None:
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
        if exclude_member_id is not None:
            stmt = stmt.where(TenantMember.id != exclude_member_id)
        result = await self.db.execute(stmt)
        existing = result.scalars().first()
        if existing:
            raise ValueError("Phone number already registered")

    async def _assert_email_available(
        self,
        tenant_id: uuid.UUID,
        email: str,
        exclude_member_id: uuid.UUID | None = None,
    ) -> None:
        """Reject an email already used by an active member of the tenant.

        Two checks: a member row may already carry the email (ghost), or
        the email may belong to a User who is already linked in this
        tenant (real account). Stored member emails are lower-cased.
        """
        normalized = normalize_email(email)
        if not normalized:
            return

        member_stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant_id,
            func.lower(TenantMember.email) == normalized,
            TenantMember.archived_at.is_(None),
        )
        if exclude_member_id is not None:
            member_stmt = member_stmt.where(TenantMember.id != exclude_member_id)
        existing = (await self.db.execute(member_stmt)).scalars().first()
        if existing is not None:
            raise ValueError("Email already registered")

        user = (
            (
                await self.db.execute(
                    select(User).where(func.lower(User.email) == normalized)
                )
            )
            .scalars()
            .first()
        )
        if user is None:
            return
        linked_stmt = select(TenantMember.id).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.user_id == user.id,
            TenantMember.archived_at.is_(None),
        )
        if exclude_member_id is not None:
            linked_stmt = linked_stmt.where(TenantMember.id != exclude_member_id)
        if (await self.db.execute(linked_stmt)).scalar_one_or_none() is not None:
            raise ValueError("Email already belongs to a member")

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
                    TenantMember.email.ilike(pattern),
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
        actor_role: str | None = None,
        **kwargs,
    ) -> TenantMember:
        """Update a member's details.

        ``actor_role`` is the requesting admin's role. Ownership is not
        transferable by an admin: only an owner may grant or revoke the
        owner role, and nobody may leave a tenant without an active owner.
        """
        member = await self._get_member_for_tenant(tenant_id, member_id)
        if member is None:
            raise ValueError("Member not found")

        requested_role = kwargs.get("role")
        if actor_role is not None:
            self._assert_role_change_allowed(
                actor_role=actor_role,
                current_role=member.role,
                requested_role=requested_role,
            )
        if (
            requested_role is not None
            and member.role == "owner"
            and requested_role != "owner"
        ):
            await self._assert_not_last_owner(tenant_id, member)

        if kwargs.get("phone"):
            await self._assert_phone_available(
                tenant_id, kwargs["phone"], exclude_member_id=member_id
            )
        if kwargs.get("email"):
            await self._assert_email_available(
                tenant_id, kwargs["email"], exclude_member_id=member_id
            )
        new_phone = kwargs.get("phone", member.phone)
        new_email = kwargs.get("email", member.email)
        if not new_phone and not new_email:
            raise ValueError("Phone or email is required")

        for key, value in kwargs.items():
            setattr(member, key, value)

        await self.db.flush()
        return member

    @staticmethod
    def _assert_role_change_allowed(
        *,
        actor_role: str,
        current_role: str | None,
        requested_role: str | None,
    ) -> None:
        """Owner-only role transitions and grants.

        An admin holding tenant authority must not be able to promote
        themselves (or a ghost they control) to owner — that unlocks tenant
        deletion — nor demote the owner who granted their access. The
        ``tenant_admin`` role is gated with ``owner`` because every staff
        check treats it as admin-equivalent.
        """
        if actor_role == "owner":
            return
        # Re-submitting the current role is not a change: the edit form sends
        # the whole row, and an admin must still be able to fix an owner's
        # phone number.
        role_changes = requested_role is not None and requested_role != current_role
        if not role_changes:
            return
        if current_role in ("owner", "tenant_admin") or requested_role in (
            "owner",
            "tenant_admin",
        ):
            raise ValueError("Only an owner can grant or change the owner role")

    async def _assert_not_last_owner(
        self, tenant_id: uuid.UUID, member: TenantMember
    ) -> None:
        """Reject removing the only active *owner* of a tenant.

        ``tenant_admin`` is staff-equivalent but cannot delete the tenant or
        grant ``owner``, so it does not replace one: a tenant left with only
        tenant_admins is undeletable and unrecoverable.
        """
        others = await self.db.execute(
            select(TenantMember.id).where(
                TenantMember.tenant_id == tenant_id,
                TenantMember.role == "owner",
                TenantMember.archived_at.is_(None),
                TenantMember.id != member.id,
            )
        )
        if others.scalar_one_or_none() is not None:
            return
        if member.role == "owner":
            raise ValueError("A tenant must keep at least one owner")

    async def remove(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        actor_id: uuid.UUID | None = None,
        reason: str | None = None,
        actor_role: str | None = None,
    ) -> None:
        """Soft-delete (archive) a member. Sets ``archived_at`` + writes
        an ``archived`` activity log entry. Hard delete is no longer
        supported; the FKs are SET NULL so transfers/events referencing
        the member are preserved with a null pointer.

        The row's ``auth_version`` is bumped so any PIN session already
        minted for it dies immediately; the archived flag then keeps new
        resolutions from succeeding.
        """
        member = await self._get_member_for_tenant(tenant_id, member_id)
        if member is None:
            raise ValueError("Member not found")
        if actor_role is not None and member.role == "owner" and actor_role != "owner":
            raise ValueError("Only an owner can remove an owner")
        if member.role == "owner":
            await self._assert_not_last_owner(tenant_id, member)

        member.archived_at = now_naive_utc()
        member.archived_reason = reason
        member.auth_version = (member.auth_version or 0) + 1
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
        actor_role: str | None = None,
    ) -> TenantMember:
        """Restore a soft-archived member. Refuses if a non-archived
        sibling already owns the same phone number.

        A restored row comes back with its role intact, so restoring an
        owner (or tenant_admin) row is an ownership grant: only an owner may
        do it.
        """
        member = await self._get_member_for_tenant(tenant_id, member_id)
        if member is None:
            raise ValueError("Member not found")
        if member.archived_at is None:
            return member

        if (
            actor_role is not None
            and actor_role != "owner"
            and member.role in ("owner", "tenant_admin")
        ):
            raise ValueError("Only an owner can restore a member with owner access")

        await self._assert_restorable(tenant_id, member)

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

    async def _assert_restorable(
        self,
        tenant_id: uuid.UUID,
        member: TenantMember,
    ) -> None:
        """Reject a restore that would resurrect a merged row or duplicate a phone."""
        if (member.archived_reason or "").startswith("merged_into:"):
            raise ValueError(
                "This member was merged into another member and cannot be restored."
            )
        if not member.phone:
            return
        collision = await self._find_phone_collision(tenant_id, member)
        if collision is not None:
            raise ValueError(
                f"Phone {member.phone} is already used by another "
                f"active member; rename before restoring."
            )

    async def _find_phone_collision(
        self,
        tenant_id: uuid.UUID,
        member: TenantMember,
    ) -> TenantMember | None:
        """Another active member already using the restored row's phone."""
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.phone == member.phone,
            TenantMember.id != member.id,
            TenantMember.archived_at.is_(None),
        )
        return (await self.db.execute(stmt)).scalars().first()

    async def _get_member_for_tenant(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> TenantMember | None:
        stmt = select(TenantMember).where(
            TenantMember.id == member_id,
            TenantMember.tenant_id == tenant_id,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
