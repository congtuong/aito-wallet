import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.shared.repository import SQLAlchemyRepository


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
        from app.models.user import User

        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError("User not found")

        hashed_pin = None
        if invite_pin:
            if not invite_pin.isdigit() or len(invite_pin) != 6:
                raise ValueError("PIN must be exactly 6 digits")
            from app.auth.password import hash_password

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
        self, user_id: uuid.UUID, invite_code: str, pin: str | None = None
    ) -> TenantMember:
        """Join a tenant using an invite code."""
        from app.models.user import User

        stmt = select(Tenant).where(Tenant.invite_code == invite_code)
        result = await self.db.execute(stmt)
        tenant = result.scalars().first()

        if not tenant:
            raise ValueError("Invalid invite code")

        # Verify PIN if required
        if tenant.invite_pin is not None:
            if not pin:
                raise ValueError("PIN is required for this group")
            from app.auth.password import verify_password

            if not verify_password(pin, tenant.invite_pin):
                raise ValueError("Invalid PIN")

        existing = await self.member_repo.get_all(
            tenant_id=tenant.id,
            user_id=user_id,
        )
        if existing:
            raise ValueError("Already a member")

        # Fetch user to get name and phone
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError("User not found")

        # Check if a ghost member with matching phone exists
        if user.phone:
            stmt = select(TenantMember).where(
                TenantMember.tenant_id == tenant.id,
                TenantMember.phone == user.phone,
                TenantMember.user_id.is_(None),
            )
            result = await self.db.execute(stmt)
            ghost = result.scalar_one_or_none()

            if ghost:
                # Link the ghost to the user
                ghost.user_id = user_id
                ghost.name = user.name
                await self.db.flush()
                return ghost

        # No ghost found, create new member
        return await self.member_repo.create(
            tenant_id=tenant.id,
            user_id=user_id,
            name=user.name,
            phone=user.phone,
            balance=0,
            role="member",
        )

    async def set_pin(
        self, tenant_id: uuid.UUID, pin: str, requester_member_id: uuid.UUID
    ) -> Tenant:
        """Set or update a tenant's invite PIN. Only admins/owners can update."""
        member = await self.member_repo.get_by_id(requester_member_id)
        if (
            not member
            or member.tenant_id != tenant_id
            or member.role not in ("admin", "owner")
        ):
            raise ValueError("Only admins or owners can update tenant")

        if not pin.isdigit() or len(pin) != 6:
            raise ValueError("PIN must be exactly 6 digits")

        from app.auth.password import hash_password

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
        """List all tenants the user is a member of."""
        stmt = select(Tenant).join(TenantMember).where(TenantMember.user_id == user_id)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def leave(self, member_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
        """Leave a tenant."""
        await self.member_repo.delete(member_id)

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
