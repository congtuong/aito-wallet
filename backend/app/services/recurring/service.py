from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cash_out import CashOut
from app.models.recurring_cash_out import RecurringCashOut
from app.models.tenant_member import TenantMember
from app.services.cash_outs.custom_split import CustomSplit
from app.services.cash_outs.equal_split import EqualSplit
from app.services.cash_outs.percentage_split import PercentageSplit
from app.services.cash_outs.service import CashOutService


class RecurringService:
    """Service for managing recurring cash outs."""

    _split_strategies = {
        "equal": EqualSplit(),
        "custom": CustomSplit(),
        "percentage": PercentageSplit(),
    }

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        tenant_id: uuid.UUID,
        created_by: uuid.UUID,
        paid_by: uuid.UUID,
        title: str,
        category: str,
        line_items: list[dict],
        cron_pattern: str,
    ) -> RecurringCashOut:
        """Create a new recurring cash out."""
        if not line_items:
            raise ValueError("At least one recurring line item is required")

        next_run = self._calculate_next_run(cron_pattern)
        serialized_line_items, total_amount = self._serialize_line_items(line_items)
        await self._validate_tenant_members(
            tenant_id, {paid_by, *self._collect_member_ids(line_items)}
        )

        recurring = RecurringCashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=title,
            category=category,
            total_amount=total_amount,
            line_items=serialized_line_items,
            cron_pattern=cron_pattern,
            next_run=next_run,
            is_active=True,
        )
        self.session.add(recurring)
        await self.session.flush()
        return recurring

    async def get(self, recurring_id: uuid.UUID) -> RecurringCashOut | None:
        """Get a recurring cash out by ID."""
        stmt = select(RecurringCashOut).where(RecurringCashOut.id == recurring_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list(
        self,
        tenant_id: uuid.UUID,
        category: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[RecurringCashOut], int]:
        """List recurring cash outs for a tenant with optional filters."""
        stmt = select(RecurringCashOut).where(RecurringCashOut.tenant_id == tenant_id)

        if category:
            stmt = stmt.where(RecurringCashOut.category == category)
        if is_active is not None:
            stmt = stmt.where(RecurringCashOut.is_active == is_active)

        # Get total count
        from sqlalchemy import func

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.session.execute(count_stmt)
        total_count = total.scalar_one()

        stmt = stmt.order_by(RecurringCashOut.created_at.desc())
        stmt = stmt.limit(page_size).offset((page - 1) * page_size)
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total_count

    async def toggle(self, recurring_id: uuid.UUID) -> RecurringCashOut:
        """Toggle pause/resume on a recurring cash out."""
        recurring = await self.get(recurring_id)
        if not recurring:
            raise ValueError(f"Recurring cash out {recurring_id} not found")

        recurring.is_active = not recurring.is_active
        await self.session.flush()
        return recurring

    async def update(
        self,
        recurring_id: uuid.UUID,
        **kwargs,
    ) -> RecurringCashOut:
        """Update a recurring cash out."""
        recurring = await self.get(recurring_id)
        if not recurring:
            raise ValueError(f"Recurring cash out {recurring_id} not found")

        for key in ["title", "cron_pattern"]:
            if key in kwargs and kwargs[key] is not None:
                setattr(recurring, key, kwargs[key])

        for key in ["paid_by", "category"]:
            if key in kwargs and kwargs[key] is not None:
                setattr(recurring, key, kwargs[key])

        if "line_items" in kwargs and kwargs["line_items"] is not None:
            await self._validate_tenant_members(
                recurring.tenant_id,
                {recurring.paid_by, *self._collect_member_ids(kwargs["line_items"])},
            )
            recurring.line_items, recurring.total_amount = self._serialize_line_items(
                kwargs["line_items"]
            )

        if "cron_pattern" in kwargs and kwargs["cron_pattern"] is not None:
            recurring.next_run = self._calculate_next_run(kwargs["cron_pattern"])

        await self.session.flush()
        return recurring

    async def delete(self, recurring_id: uuid.UUID) -> bool:
        """Delete a recurring cash out."""
        recurring = await self.get(recurring_id)
        if not recurring:
            return False

        await self.session.delete(recurring)
        await self.session.flush()
        return True

    async def execute(self, recurring_id: uuid.UUID) -> CashOut:
        """Execute a recurring cash out to create a cash out."""
        recurring = await self.get(recurring_id)
        if not recurring:
            raise ValueError(f"Recurring cash out {recurring_id} not found")

        if not recurring.is_active:
            raise ValueError("Cannot execute inactive recurring cash out")

        cash_out = await CashOutService(self.session).create(
            tenant_id=recurring.tenant_id,
            created_by=recurring.created_by,
            paid_by=recurring.paid_by,
            title=recurring.title,
            category=recurring.category,
            line_items_data=self._deserialize_line_items(recurring.line_items),
        )

        recurring.next_run = self._calculate_next_run(recurring.cron_pattern)
        await self.session.flush()
        return cash_out

    def _serialize_line_items(self, line_items: list[dict]) -> tuple[str, int]:
        """Serialize recurring line item templates and compute total amount."""
        serialized_items: list[dict] = []
        total_amount = 0

        for item in line_items:
            participant_ids = [
                str(uuid.UUID(str(member_id))) for member_id in item["participant_ids"]
            ]
            if not participant_ids:
                raise ValueError(
                    "Each recurring line item must have at least one participant"
                )
            if len(set(participant_ids)) != len(participant_ids):
                raise ValueError(
                    "Duplicate participants are not allowed within a line item"
                )

            quantity = int(item["quantity"])
            unit_price = int(item["unit_price"])
            if quantity <= 0:
                raise ValueError("Recurring line item quantity must be greater than 0")
            if unit_price <= 0:
                raise ValueError(
                    "Recurring line item unit_price must be greater than 0"
                )

            amount = quantity * unit_price
            total_amount += amount
            split_type = self._normalize_split_type(item.get("split_type"))
            custom_amounts = self._normalize_split_values(item.get("custom_amounts"))
            percentages = self._normalize_split_values(item.get("percentages"))
            self._validate_split_configuration(
                split_type,
                participant_ids,
                custom_amounts,
                percentages,
            )
            serialized_items.append(
                {
                    "description": item["description"],
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "split_type": split_type,
                    "participant_ids": participant_ids,
                    "custom_amounts": custom_amounts,
                    "percentages": percentages,
                }
            )

        return json.dumps(serialized_items), total_amount

    def _deserialize_line_items(self, payload: str) -> list[dict]:
        """Deserialize recurring line items for cash-out execution."""
        return [
            {
                "description": item["description"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "split_type": item.get("split_type", "equal"),
                "participant_ids": [
                    uuid.UUID(member_id) for member_id in item["participant_ids"]
                ],
                "custom_amounts": item.get("custom_amounts"),
                "percentages": item.get("percentages"),
            }
            for item in json.loads(payload)
        ]

    def _collect_member_ids(self, line_items: list[dict]) -> set[uuid.UUID]:
        """Collect all line-level participants from recurring templates."""
        return {
            uuid.UUID(str(member_id))
            for item in line_items
            for member_id in item["participant_ids"]
        }

    def _normalize_split_type(self, split_type: str | None) -> str:
        normalized = split_type or "equal"
        if normalized not in self._split_strategies:
            raise ValueError(f"Unsupported split type: {normalized}")
        return normalized

    def _normalize_split_values(self, raw_values: dict | None) -> dict[str, int] | None:
        if not raw_values:
            return None

        normalized: dict[str, int] = {}
        for member_id, value in raw_values.items():
            normalized[str(uuid.UUID(str(member_id)))] = int(value)
        return normalized

    def _validate_split_configuration(
        self,
        split_type: str,
        participant_ids: list[str],
        custom_amounts: dict[str, int] | None,
        percentages: dict[str, int] | None,
    ) -> None:
        participant_keys = set(participant_ids)

        if split_type == "custom":
            if set((custom_amounts or {}).keys()) != participant_keys:
                raise ValueError(
                    "Custom split amounts must be provided for each selected participant"
                )

        if split_type == "percentage":
            if set((percentages or {}).keys()) != participant_keys:
                raise ValueError(
                    "Percentages must be provided for each selected participant"
                )

    async def _validate_tenant_members(
        self, tenant_id: uuid.UUID, member_ids: set[uuid.UUID]
    ) -> None:
        """Ensure all recurring members exist within the tenant."""
        stmt = select(TenantMember.id).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.id.in_(member_ids),
        )
        result = await self.session.execute(stmt)
        if set(result.scalars().all()) != member_ids:
            raise ValueError(
                "One or more recurring members do not belong to the tenant"
            )

    def _calculate_next_run(self, cron_pattern: str) -> datetime:
        """Calculate the next run date based on cron pattern."""
        now = datetime.now(timezone.utc)
        parts = cron_pattern.split(":")

        if len(parts) != 2:
            raise ValueError(f"Invalid cron_pattern: {cron_pattern}")

        frequency, value = parts

        if frequency == "weekly":
            # Value is day of week: mon, tue, wed, thu, fri, sat, sun
            day_map = {
                "mon": 0,
                "tue": 1,
                "wed": 2,
                "thu": 3,
                "fri": 4,
                "sat": 5,
                "sun": 6,
            }

            if value not in day_map:
                raise ValueError(f"Invalid day for weekly pattern: {value}")

            target_day = day_map[value]
            days_ahead = target_day - now.weekday()

            if days_ahead <= 0:
                # If today or already passed this week, go to next week
                days_ahead += 7

            next_run = now + timedelta(days=days_ahead)
            # Set to 9 AM local time (approximately)
            next_run = next_run.replace(hour=9, minute=0, second=0, microsecond=0)
            return next_run

        elif frequency == "monthly":
            # Value is day of month (1-31)
            try:
                day_of_month = int(value)
            except ValueError:
                raise ValueError(f"Invalid day for monthly pattern: {value}")

            if day_of_month < 1 or day_of_month > 31:
                raise ValueError(
                    f"Day of month must be between 1 and 31, got: {day_of_month}"
                )

            # Start with current month
            next_run = now.replace(
                day=day_of_month, hour=9, minute=0, second=0, microsecond=0
            )

            # If this day has already passed this month, move to next month
            if next_run <= now:
                # Move to next month
                if next_run.month == 12:
                    next_run = next_run.replace(year=next_run.year + 1, month=1)
                else:
                    next_run = next_run.replace(month=next_run.month + 1)

                # Handle case where day doesn't exist in next month (e.g., Feb 31)
                # Clamp to last day of month
                from calendar import monthrange

                last_day = monthrange(next_run.year, next_run.month)[1]
                if day_of_month > last_day:
                    next_run = next_run.replace(day=last_day)

            return next_run

        else:
            raise ValueError(f"Invalid frequency in cron_pattern: {frequency}")
