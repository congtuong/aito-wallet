import uuid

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

    async def list(
        self, tenant_id: uuid.UUID, page: int = 1, page_size: int = 20
    ) -> tuple[list[TenantMember], int]:
        """List all members of a tenant with their balances."""
        stmt = (
            select(TenantMember)
            .where(TenantMember.tenant_id == tenant_id)
            .order_by(TenantMember.name.asc())
        )
        return await self.member_repo.get_paginated(
            stmt=stmt, page=page, page_size=page_size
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

    async def remove(self, tenant_id: uuid.UUID, member_id: uuid.UUID) -> None:
        """Remove a member from a tenant."""
        member = await self._get_member_for_tenant(tenant_id, member_id)
        if member is None:
            raise ValueError("Member not found")

        await self.db.delete(member)
        await self.db.flush()

    async def auto_link_ghost(
        self, user_id: uuid.UUID, phone: str, user_name: str
    ) -> None:
        """Link ghost members with matching phone to a newly registered user."""

        stmt = select(TenantMember).where(
            TenantMember.phone == phone,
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
