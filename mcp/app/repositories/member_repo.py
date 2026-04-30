"""Member repository with tenant-specific queries."""
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.tenant_member import TenantMember
from app.repositories.base import SQLAlchemyRepository


class MemberRepo(SQLAlchemyRepository):
    """Repository for TenantMember model."""

    def __init__(self, session: AsyncSession):
        super().__init__(TenantMember, session)

    async def get_by_tenant(
        self, tenant_id: uuid.UUID, search: str | None = None
    ) -> list[TenantMember]:
        """Get all members for a tenant, optionally filtered by name search."""
        stmt = select(TenantMember).where(TenantMember.tenant_id == tenant_id)
        if search:
            stmt = stmt.where(TenantMember.name.ilike(f"%{search}%"))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_name(self, tenant_id: uuid.UUID, name: str) -> TenantMember | None:
        """Get a member by name within a tenant."""
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.name == name,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_balance(self, tenant_id: uuid.UUID, name: str) -> int | None:
        """Get the balance for a member by name."""
        member = await self.get_by_name(tenant_id, name)
        return member.balance if member else None
