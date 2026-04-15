import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cash_out import CashOut, CashOutParticipant
from app.models.recurring_cash_out import RecurringCashOut
from app.services.cash_outs.custom_split import CustomSplit
from app.services.cash_outs.equal_split import EqualSplit
from app.services.cash_outs.percentage_split import PercentageSplit
from app.services.cash_outs.protocols import SplitStrategy


class RecurringService:
    """Service for managing recurring cash outs."""

    # Map split types to strategy instances
    _strategies: dict[str, SplitStrategy] = {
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
        total_amount: int,
        split_type: str,
        participant_ids: list[uuid.UUID],
        cron_pattern: str,
        custom_splits: dict[str, int] | None = None,
    ) -> RecurringCashOut:
        """Create a new recurring cash out."""
        # Validate paid_by is in participants
        if paid_by not in participant_ids:
            raise ValueError("paid_by must be a participant")

        # Validate split_type
        strategy = self._strategies.get(split_type)
        if not strategy:
            raise ValueError(f"Unknown split_type: {split_type}")

        # Validate custom_splits provided for custom/percentage
        if split_type in ["custom", "percentage"] and not custom_splits:
            raise ValueError(f"custom_splits required for split_type '{split_type}'")

        # Calculate next_run
        next_run = self._calculate_next_run(cron_pattern)

        # Convert participant_ids to JSON
        participant_ids_json = json.dumps([str(pid) for pid in participant_ids])

        # Convert custom_splits to JSON if provided
        custom_splits_json = json.dumps(custom_splits) if custom_splits else None

        # Create recurring cash out
        recurring = RecurringCashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=title,
            category=category,
            total_amount=total_amount,
            split_type=split_type,
            participant_ids=participant_ids_json,
            custom_splits=custom_splits_json,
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
    ) -> list[RecurringCashOut]:
        """List recurring cash outs for a tenant with optional filters."""
        stmt = select(RecurringCashOut).where(RecurringCashOut.tenant_id == tenant_id)

        if category:
            stmt = stmt.where(RecurringCashOut.category == category)
        if is_active is not None:
            stmt = stmt.where(RecurringCashOut.is_active == is_active)

        stmt = stmt.order_by(RecurringCashOut.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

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

        # Update allowed fields
        for key in ["title", "total_amount", "split_type", "cron_pattern"]:
            if key in kwargs and kwargs[key] is not None:
                setattr(recurring, key, kwargs[key])

        # Handle participant_ids update
        if "participant_ids" in kwargs and kwargs["participant_ids"] is not None:
            participant_ids_json = json.dumps(
                [str(pid) for pid in kwargs["participant_ids"]]
            )
            recurring.participant_ids = participant_ids_json

        # Handle custom_splits update
        if "custom_splits" in kwargs:
            custom_splits_json = (
                json.dumps(kwargs["custom_splits"]) if kwargs["custom_splits"] else None
            )
            recurring.custom_splits = custom_splits_json

        # Recalculate next_run if cron_pattern changed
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

        # Parse participant_ids and custom_splits
        participant_ids = [
            uuid.UUID(pid) for pid in json.loads(recurring.participant_ids)
        ]
        custom_splits = (
            json.loads(recurring.custom_splits) if recurring.custom_splits else None
        )

        # Create cash out using the split strategies
        strategy = self._strategies.get(recurring.split_type)
        if not strategy:
            raise ValueError(f"Unknown split_type: {recurring.split_type}")

        # Calculate shares
        config = None
        if recurring.split_type == "custom" and custom_splits:
            config = {"amounts": custom_splits}
        elif recurring.split_type == "percentage" and custom_splits:
            config = {"percentages": custom_splits}

        participant_id_strs = [str(pid) for pid in participant_ids]
        shares = strategy.calculate(recurring.total_amount, participant_id_strs, config)

        # Create cash out
        cash_out = CashOut(
            tenant_id=recurring.tenant_id,
            created_by=recurring.created_by,
            paid_by=recurring.paid_by,
            title=recurring.title,
            category=recurring.category,
            total_amount=recurring.total_amount,
            split_type=recurring.split_type,
            status="open",
            notes=None,
        )
        self.session.add(cash_out)
        await self.session.flush()

        # Create participants
        for pid in participant_ids:
            participant = CashOutParticipant(
                cash_out_id=cash_out.id,
                member_id=pid,
                share_amount=shares[str(pid)],
            )
            self.session.add(participant)

        # Update recurring's next_run
        recurring.next_run = self._calculate_next_run(recurring.cron_pattern)

        await self.session.flush()
        return cash_out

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
