"""BankConfig repository with tenant-specific operations."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bank_config import BankConfig
from app.repositories.base import SQLAlchemyRepository


class BankConfigRepo(SQLAlchemyRepository):
    """Repository for BankConfig model."""

    def __init__(self, session: AsyncSession):
        super().__init__(BankConfig, session)

    async def list_by_tenant(
        self, tenant_id: uuid.UUID, bank_name: str | None = None
    ) -> list[BankConfig]:
        """List all bank configs for a tenant, optionally filtered by bank name."""
        stmt = select(BankConfig).where(BankConfig.tenant_id == tenant_id)
        if bank_name:
            stmt = stmt.where(
                BankConfig.bank_name.ilike(f"%{bank_name}%")
                | BankConfig.bank_short_name.ilike(f"%{bank_name}%")
            )
        stmt = stmt.order_by(BankConfig.is_default.desc(), BankConfig.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id_tenant(
        self, config_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> BankConfig | None:
        """Get a bank config by ID within a tenant."""
        stmt = select(BankConfig).where(
            BankConfig.id == config_id,
            BankConfig.tenant_id == tenant_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_default(self, tenant_id: uuid.UUID) -> BankConfig | None:
        """Get the default bank config for a tenant."""
        stmt = select(BankConfig).where(
            BankConfig.tenant_id == tenant_id,
            BankConfig.is_default.is_(True),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
