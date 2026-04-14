"""Payment repository with tenant-specific operations."""
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.payment import Payment
from app.repositories.base import SQLAlchemyRepository


class PaymentRepo(SQLAlchemyRepository):
    """Repository for Payment model."""

    def __init__(self, session: AsyncSession):
        super().__init__(Payment, session)

    async def list_by_tenant(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
    ) -> list[Payment]:
        """List payments for a tenant with optional filters."""
        stmt = select(Payment).where(Payment.tenant_id == tenant_id)

        if status:
            stmt = stmt.where(Payment.status == status)

        stmt = stmt.order_by(Payment.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
