import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_member import TenantMember
from app.shared.repository import SQLAlchemyRepository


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
        # Check for duplicate phone within the tenant
        if phone:
            stmt = select(TenantMember).where(
                TenantMember.tenant_id == tenant_id,
                TenantMember.phone == phone,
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

    async def list(self, tenant_id: uuid.UUID) -> list[TenantMember]:
        """List all members of a tenant with their balances."""
        return await self.member_repo.get_all(tenant_id=tenant_id)

    async def update(
        self,
        member_id: uuid.UUID,
        **kwargs,
    ) -> TenantMember:
        """Update a member's details."""
        member = await self.member_repo.update(member_id, **kwargs)
        if member is None:
            raise ValueError("Member not found")
        return member

    async def remove(self, member_id: uuid.UUID) -> None:
        """Remove a member from a tenant."""
        await self.member_repo.delete(member_id)

    async def auto_link_ghost(self, user_id: uuid.UUID, phone: str) -> None:
        """Link ghost members with matching phone to a newly registered user."""
        stmt = select(TenantMember).where(
            TenantMember.phone == phone,
            TenantMember.user_id.is_(None),
        )
        result = await self.db.execute(stmt)
        ghost_members = result.scalars().all()

        for ghost in ghost_members:
            await self.member_repo.update(ghost.id, user_id=user_id)
