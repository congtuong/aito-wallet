"""RecurringCashOut repository with tenant-specific operations."""

import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.models.recurring_cash_out import RecurringCashOut
from courtpay_mcp.repositories.base import SQLAlchemyRepository


def _apply_template_updates(recurring: RecurringCashOut, kwargs: dict) -> None:
    """Apply the given attributes onto a recurring template model."""
    for key, value in kwargs.items():
        if hasattr(recurring, key):
            if key == "line_items" and isinstance(value, list):
                value = json.dumps(value)
            setattr(recurring, key, value)


class RecurringRepo(SQLAlchemyRepository):
    """Repository for RecurringCashOut model."""

    def __init__(self, session: AsyncSession):
        super().__init__(RecurringCashOut, session)

    async def list_by_tenant(
        self,
        tenant_id: uuid.UUID,
        is_active: bool | None = None,
        category: str | None = None,
        title_search: str | None = None,
    ) -> list[RecurringCashOut]:
        """List recurring templates for a tenant with optional filters."""
        stmt = select(RecurringCashOut).where(RecurringCashOut.tenant_id == tenant_id)

        if is_active is not None:
            stmt = stmt.where(RecurringCashOut.is_active == is_active)
        if category:
            stmt = stmt.where(RecurringCashOut.category == category)
        if title_search:
            stmt = stmt.where(RecurringCashOut.title.ilike(f"%{title_search}%"))

        stmt = stmt.order_by(RecurringCashOut.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id_tenant(
        self, recurring_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> RecurringCashOut | None:
        """Get a recurring template by ID within a tenant."""
        stmt = select(RecurringCashOut).where(
            RecurringCashOut.id == recurring_id,
            RecurringCashOut.tenant_id == tenant_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_template(
        self,
        tenant_id: uuid.UUID,
        created_by: uuid.UUID,
        paid_by: uuid.UUID,
        title: str,
        category: str,
        total_amount: int,
        discount_amount: int,
        line_items: list[dict],
        cron_pattern: str,
    ) -> RecurringCashOut:
        """Create a new recurring template."""
        recurring = RecurringCashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=title,
            category=category,
            total_amount=total_amount,
            discount_amount=discount_amount,
            line_items=json.dumps(line_items),
            cron_pattern=cron_pattern,
            is_active=True,
        )
        self.session.add(recurring)
        await self.session.flush()
        return recurring

    async def update_template(
        self, recurring_id: uuid.UUID, tenant_id: uuid.UUID, **kwargs
    ) -> RecurringCashOut:
        """Update a recurring template."""
        recurring = await self.get_by_id_tenant(recurring_id, tenant_id)
        if not recurring:
            raise ValueError(f"Recurring template {recurring_id} not found")

        _apply_template_updates(recurring, kwargs)

        await self.session.flush()
        return recurring

    async def toggle_active(
        self, recurring_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> RecurringCashOut:
        """Toggle a recurring template active/paused state."""
        recurring = await self.get_by_id_tenant(recurring_id, tenant_id)
        if not recurring:
            raise ValueError(f"Recurring template {recurring_id} not found")

        recurring.is_active = not recurring.is_active
        await self.session.flush()
        return recurring

    async def delete_template(
        self, recurring_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> None:
        """Delete a recurring template."""
        recurring = await self.get_by_id_tenant(recurring_id, tenant_id)
        if not recurring:
            raise ValueError(f"Recurring template {recurring_id} not found")

        await self.session.delete(recurring)
        await self.session.flush()
