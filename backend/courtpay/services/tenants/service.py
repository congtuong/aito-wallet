import logging
import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.auth.errors import PinRequiredError
from courtpay.services.members.balance import credit, remaining_debt
from courtpay.shared.activity import log_activity
from courtpay.shared.time import now_utc
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.utils.email import normalize_email

logger = logging.getLogger(__name__)


class AmbiguousGhostMatchError(ValueError):
    """Phone and email point at two different ghost rows.

    Linking either one could hijack the other member's history, so the
    join stops and asks for an admin merge instead.
    """


async def _tenant_by_invite_code(db, invite_code: str) -> Tenant:
    """Look up a tenant by its invite code."""
    stmt = select(Tenant).where(Tenant.invite_code == invite_code)
    tenant = (await db.execute(stmt)).scalars().first()
    if tenant is None:
        raise ValueError("Invalid invite code")
    return tenant


async def _tenant_by_share_token(db, share_token: str, tenant_id) -> Tenant:
    """Look up a tenant by id and validate its share token."""
    import hmac

    stmt = select(Tenant).where(Tenant.id == tenant_id)
    tenant = (await db.execute(stmt)).scalars().first()
    if tenant is None:
        raise ValueError("Tenant not found")
    # share_token may be NULL on tenants created before share_token was
    # added; treat as missing auth. asyncpg returns UUID objects for
    # the column even though the type annotation says str; coerce to
    # str so hmac.compare_digest (which requires matching primitive
    # types) doesn't TypeError. (Tests use a custom SQLite UUID type
    # that round-trips through str, which is why the in-process
    # service-layer test didn't catch this — only the live DB did.)
    stored = str(tenant.share_token) if tenant.share_token else ""
    if not stored or not hmac.compare_digest(stored, share_token):
        raise ValueError("Invalid share token")
    return tenant


def _assert_can_manage_pin(member, tenant_id: uuid.UUID) -> None:
    """Raise unless ``member`` may manage the tenant's invite PIN."""
    if (
        not member
        or member.tenant_id != tenant_id
        or member.role not in ("admin", "owner")
    ):
        raise ValueError("Only admins or owners can update tenant")


class TenantService:
    def __init__(
        self,
        db: AsyncSession,
        tenant_repo: SQLAlchemyRepository | None = None,
        member_repo: SQLAlchemyRepository | None = None,
    ):
        self.db = db
        self.tenant_repo = tenant_repo or SQLAlchemyRepository(Tenant, db)
        self.member_repo = member_repo or SQLAlchemyRepository(TenantMember, db)

    async def create(
        self, user_id: uuid.UUID, name: str, invite_pin: str | None = None
    ) -> Tenant:
        """Create a new tenant and make the creator an owner member."""
        invite_code = secrets.token_urlsafe(8)

        # Fetch user to get name and phone
        from courtpay.models.user import User

        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError("User not found")

        hashed_pin = None
        if invite_pin:
            if not invite_pin.isdigit() or len(invite_pin) != 6:
                raise ValueError("PIN must be exactly 6 digits")
            from courtpay.auth.password import hash_password

            hashed_pin = hash_password(invite_pin)

        tenant = await self.tenant_repo.create(
            name=name,
            invite_code=invite_code,
            invite_pin=hashed_pin,
        )

        await self.member_repo.create(
            tenant_id=tenant.id,
            user_id=user_id,
            name=user.name,
            phone=user.phone,
            balance=0,
            role="owner",
        )

        return tenant

    async def join(
        self,
        user_id: uuid.UUID,
        invite_code: str | None = None,
        pin: str | None = None,
        *,
        share_token: str | None = None,
        tenant_id: uuid.UUID | None = None,
        ghost_member_id: uuid.UUID | None = None,
    ) -> TenantMember:
        """Join a tenant via invite code OR via share-token gating.

        Two entry points converge on the same TenantMember write:

        - invite_code: legacy path. Tenant resolved by ``Tenant.invite_code``.
        - share_token + tenant_id: post-onboarding wiring. Tenant resolved by
          ``tenant_id`` and authenticated by constant-time compare against
          ``tenant.share_token``. Lets a brand-new user open
          ``/t/{tid}/share?share_token=…`` → onboard → register → be attached
          to the share tenant without ever learning the invite_code.

        ``ghost_member_id`` is the member row a PIN sign-in at the shared
        link proved the caller is. When it is given, that row is the one
        the join takes over — including a row that has no phone on file,
        which the phone match cannot find.
        """
        tenant = await self._resolve_join_tenant(
            invite_code=invite_code,
            share_token=share_token,
            tenant_id=tenant_id,
        )

        # Verify PIN if required
        self._verify_join_pin(tenant, pin)

        existing = await self.member_repo.get_all(
            tenant_id=tenant.id,
            user_id=user_id,
        )
        if existing:
            raise ValueError("Already a member")

        user = await self._get_join_user(user_id)

        # Identity-match ghost-merge: an active ghost row that shares
        # the new user's E.164 phone OR canonical email is linked instead
        # of creating a duplicate. If the two keys point at different
        # ghosts the match is ambiguous and is left for the admin merge;
        # silently choosing one could hijack the other's history. Bumps
        # ``auth_version`` so any outstanding ghost JWT is rejected.
        linked_ghost = await self._merge_ghost_for_identity(tenant.id, user)
        if linked_ghost is not None:
            # Ghost row was linked; skip the create to avoid a
            # duplicate (tenant_id, user_id) row pair.
            return linked_ghost

        if ghost_member_id is not None:
            # The caller proved at the shared link that they are this
            # member. Their row may carry no phone — the phone match
            # above cannot see it — so the proven row is linked here.
            linked_ghost = await self._merge_ghost_by_id(
                tenant.id, user, ghost_member_id
            )
            if linked_ghost is not None:
                return linked_ghost

        # No matching ghost — fresh member write.
        return await self.member_repo.create(
            tenant_id=tenant.id,
            user_id=user_id,
            name=user.name,
            phone=user.phone,
            balance=0,
            role="member",
        )

    async def _resolve_join_tenant(
        self,
        *,
        invite_code: str | None,
        share_token: str | None,
        tenant_id: uuid.UUID | None,
    ) -> Tenant:
        """Resolve the tenant a join request targets.

        Either the legacy ``invite_code`` path or the share-token path
        (``share_token`` + ``tenant_id``) must be supplied.
        """
        if invite_code:
            return await _tenant_by_invite_code(self.db, invite_code)
        if share_token and tenant_id is not None:
            return await _tenant_by_share_token(self.db, share_token, tenant_id)
        raise ValueError("invite_code or (share_token + tenant_id) required")

    def _verify_join_pin(self, tenant: Tenant, pin: str | None) -> None:
        """Enforce the tenant's invite PIN when one is configured."""
        if tenant.invite_pin is not None:
            if not pin:
                raise PinRequiredError(tenant_id=str(tenant.id))
            from courtpay.auth.password import verify_password

            if not verify_password(pin, tenant.invite_pin):
                raise ValueError("Invalid PIN")

    async def _get_join_user(self, user_id: uuid.UUID) -> User:
        """Fetch the joining user (needed for name + phone on the member row)."""
        from courtpay.models.user import User

        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError("User not found")
        return user

    async def _merge_ghost_by_id(
        self,
        tenant_id: uuid.UUID,
        user: User,
        member_id: uuid.UUID,
    ) -> TenantMember | None:
        """Link the exact ghost row a PIN sign-in proved the caller is.

        The phone match cannot see a row that carries no phone, and the
        legacy per-member links are exactly those rows. The caller proves
        the row with the access token the sign-in minted, so this links
        that row and no other.

        The row's phone and email are filled in from the account when they
        are empty and free in this tenant — they are how the member is
        identified at the shared link from then on.

        Returns the linked row, or ``None`` when the id does not name an
        active ghost row of this tenant.
        """
        from sqlalchemy import select

        stmt = select(TenantMember).where(
            TenantMember.id == member_id,
            TenantMember.tenant_id == tenant_id,
            TenantMember.user_id.is_(None),
            TenantMember.archived_at.is_(None),
        )
        ghost = (await self.db.execute(stmt)).scalars().first()
        if ghost is None:
            return None

        return await self._link_ghost_to_user(
            tenant_id=tenant_id,
            ghost=ghost,
            user=user,
        )

    async def _claim_phone_for_ghost(
        self,
        tenant_id: uuid.UUID,
        ghost: TenantMember,
        phone: str,
    ) -> None:
        """Give a phone-less ghost row the account's number, when it is free.

        The phone is unique inside a tenant, so a number another member
        already uses is left alone: the row keeps working through the
        link it was created under.
        """
        from sqlalchemy import select

        taken = await self.db.execute(
            select(TenantMember.id).where(
                TenantMember.tenant_id == tenant_id,
                TenantMember.phone == phone,
                TenantMember.archived_at.is_(None),
                TenantMember.id != ghost.id,
            )
        )
        if taken.scalar_one_or_none() is not None:
            return
        ghost.phone = phone
        await self.db.flush()

    async def _claim_email_for_ghost(
        self,
        tenant_id: uuid.UUID,
        ghost: TenantMember,
        email: str,
    ) -> None:
        """Give a phone-less ghost row the account's email, when it is free."""
        normalized = normalize_email(email)
        if not normalized:
            return
        taken = await self.db.execute(
            select(TenantMember.id).where(
                TenantMember.tenant_id == tenant_id,
                func.lower(TenantMember.email) == normalized,
                TenantMember.archived_at.is_(None),
                TenantMember.id != ghost.id,
            )
        )
        if taken.scalar_one_or_none() is not None:
            return
        ghost.email = normalized
        await self.db.flush()

    async def _link_ghost_to_user(
        self,
        *,
        tenant_id: uuid.UUID,
        ghost: TenantMember,
        user: User,
    ) -> TenantMember:
        """Hand a ghost row over to the account, and record the handover."""
        from courtpay.shared.activity import log_activity

        if ghost.phone is None and user.phone:
            await self._claim_phone_for_ghost(tenant_id, ghost, user.phone)
        if ghost.email is None and user.email:
            await self._claim_email_for_ghost(tenant_id, ghost, user.email)

        ghost.user_id = user.id
        ghost.pin_hash = None
        ghost.pin_disabled_at = None
        ghost.auth_version = (ghost.auth_version or 0) + 1
        await self.db.flush()

        await log_activity(
            session=self.db,
            tenant_id=tenant_id,
            # ``member_id`` FKs to tenant_members.id. The ghost row that
            # was just linked is the right anchor — the row's own id is
            # a valid TenantMember.id. The registering user is the
            # implicit actor; activity rows don't carry user-actor.
            member_id=ghost.id,
            action="ghost_merged",
            entity_type="member",
            entity_id=ghost.id,
        )
        return ghost

    async def _merge_ghost_for_identity(
        self,
        tenant_id: uuid.UUID,
        user: User,
    ) -> TenantMember | None:
        """Find an active ghost by the account's phone OR email and link it.

        The two keys must point at the same row. If the phone matches one
        ghost and the email another, the match is ambiguous: we return
        None instead of choosing one, and the admin merge resolves it.
        """
        phone_ghost = (
            await self._find_ghost_by_phone(tenant_id, user.phone)
            if user.phone
            else None
        )
        email_ghost = (
            await self._find_ghost_by_email(tenant_id, user.email)
            if user.email
            else None
        )
        if (
            phone_ghost is not None
            and email_ghost is not None
            and phone_ghost.id != email_ghost.id
        ):
            logger.warning(
                "Ambiguous ghost match in tenant %s: phone -> %s, email -> %s",
                tenant_id,
                phone_ghost.id,
                email_ghost.id,
            )
            raise AmbiguousGhostMatchError(
                "Phone and email match different member records. "
                "Ask an admin to merge them before joining."
            )

        ghost = phone_ghost or email_ghost
        if ghost is None:
            return None

        return await self._link_ghost_to_user(
            tenant_id=tenant_id,
            ghost=ghost,
            user=user,
        )

    async def _find_ghost_by_phone(
        self,
        tenant_id: uuid.UUID,
        phone: str,
    ) -> TenantMember | None:
        """The active ghost row carrying this E.164 phone, if any."""
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.user_id.is_(None),
            TenantMember.phone == phone,
            TenantMember.archived_at.is_(None),
        )
        return (await self.db.execute(stmt)).scalars().first()

    async def _find_ghost_by_email(
        self,
        tenant_id: uuid.UUID,
        email: str,
    ) -> TenantMember | None:
        """The active ghost row carrying this canonical email, if any."""
        normalized = normalize_email(email)
        if not normalized:
            return None
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.user_id.is_(None),
            func.lower(TenantMember.email) == normalized,
            TenantMember.archived_at.is_(None),
        )
        return (await self.db.execute(stmt)).scalars().first()

    async def set_pin(
        self, tenant_id: uuid.UUID, pin: str, requester_member_id: uuid.UUID
    ) -> Tenant:
        """Set or update a tenant's invite PIN. Only admins/owners can update."""
        member = await self.member_repo.get_by_id(requester_member_id)
        _assert_can_manage_pin(member, tenant_id)

        if not pin.isdigit() or len(pin) != 6:
            raise ValueError("PIN must be exactly 6 digits")

        from courtpay.auth.password import hash_password

        hashed = hash_password(pin)
        tenant = await self.tenant_repo.update(tenant_id, invite_pin=hashed)
        if tenant is None:
            raise ValueError("Tenant not found")
        return tenant

    async def remove_pin(
        self, tenant_id: uuid.UUID, requester_member_id: uuid.UUID
    ) -> Tenant:
        """Remove a tenant's invite PIN. Only admins/owners can update."""
        member = await self.member_repo.get_by_id(requester_member_id)
        if (
            not member
            or member.tenant_id != tenant_id
            or member.role not in ("admin", "owner")
        ):
            raise ValueError("Only admins or owners can update tenant")

        tenant = await self.tenant_repo.update(tenant_id, invite_pin=None)
        if tenant is None:
            raise ValueError("Tenant not found")
        return tenant

    async def list_for_user(self, user_id: uuid.UUID) -> list[Tenant]:
        """List the tenants the user is an active member of.

        Archived memberships are excluded: leaving a club archives the row
        (the ledger keeps referencing it), and the club must disappear from
        the account's tenant list afterwards.
        """
        stmt = (
            select(Tenant)
            .join(TenantMember)
            .where(
                TenantMember.user_id == user_id,
                TenantMember.archived_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def leave(self, member_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
        """Leave a tenant by archiving the membership.

        The row used to be hard-deleted. Every ledger foreign key is
        ``ON DELETE SET NULL``, so a debtor could erase what they owed simply
        by leaving, the remaining members' credit detached with no
        recalculation, and the only owner could leave an ownerless tenant.
        Archiving keeps the history and the debts; a member with a non-zero
        balance must settle first.
        """
        member = await self.member_repo.get_by_id(member_id)
        if member is None or member.tenant_id != tenant_id:
            raise ValueError("Member not found")

        if member.role == "owner":
            siblings = await self.db.execute(
                select(func.count())
                .select_from(TenantMember)
                .where(
                    TenantMember.tenant_id == tenant_id,
                    TenantMember.role == "owner",
                    TenantMember.id != member_id,
                    TenantMember.archived_at.is_(None),
                )
            )
            if (siblings.scalar() or 0) == 0:
                raise ValueError(
                    "You are the last owner. Hand over ownership or delete the "
                    "tenant instead of leaving."
                )

        owed = await remaining_debt(self.db, member_id)
        held = await credit(self.db, member_id)
        if owed or held:
            raise ValueError(
                "Settle your balance before leaving "
                f"(you owe {owed:,} VND, you are owed {held:,} VND)."
            )

        member.archived_at = now_utc()
        await log_activity(self.db, tenant_id, member_id, "left", "member", member_id)
        await self.db.flush()

    async def update(
        self, tenant_id: uuid.UUID, name: str, requester_member_id: uuid.UUID
    ) -> Tenant:
        """Update a tenant's editable fields. Only admins/owners can update."""
        member = await self.member_repo.get_by_id(requester_member_id)
        if (
            not member
            or member.tenant_id != tenant_id
            or member.role not in ("admin", "owner")
        ):
            raise ValueError("Only admins or owners can update tenant")

        tenant = await self.tenant_repo.update(tenant_id, name=name)
        if tenant is None:
            raise ValueError("Tenant not found")
        return tenant

    async def delete(
        self,
        tenant_id: uuid.UUID,
        owner_member_id: uuid.UUID,
    ) -> None:
        """Delete a tenant. Only the owner can delete."""
        member = await self.member_repo.get_by_id(owner_member_id)
        if not member or member.tenant_id != tenant_id or member.role != "owner":
            raise ValueError("Only owner can delete")

        await self.tenant_repo.delete(tenant_id)
