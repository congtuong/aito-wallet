from __future__ import annotations

import json
import logging
import uuid
from decimal import Decimal
from calendar import monthrange
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut
from courtpay.models.recurring_cash_out import RecurringCashOut
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.line_item_slots import validate_participant_slots
from courtpay.services.cash_outs.custom_split import CustomSplit
from courtpay.services.cash_outs.equal_split import EqualSplit
from courtpay.services.cash_outs.percentage_split import PercentageSplit
from courtpay.services.cash_outs.port import new_cash_out_service
from courtpay.services.cash_outs.split_normalization import (
    normalize_split_type,
    normalize_split_values,
)
from courtpay.shared.activity import log_activity
from courtpay.shared.money import MAX_LINE_QUANTITY, line_subtotal, parse_quantity
from courtpay.shared.roles import is_staff
from courtpay.shared.time import now_utc


logger = logging.getLogger(__name__)


def _copy_present_fields(target: object, kwargs: dict, keys: list[str]) -> None:
    """Copy the given scalar keys from ``kwargs`` onto ``target`` when present."""
    for key in keys:
        if key in kwargs and kwargs[key] is not None:
            setattr(target, key, kwargs[key])


def _normalize_participant_ids(item: dict) -> list[str]:
    """Normalize and validate the participant IDs of a single line item."""
    participant_ids = [
        str(uuid.UUID(str(member_id))) for member_id in item["participant_ids"]
    ]
    if not participant_ids:
        raise ValueError("Each recurring line item must have at least one participant")
    if len(set(participant_ids)) != len(participant_ids):
        raise ValueError("Duplicate participants are not allowed within a line item")
    return participant_ids


def _read_line_amounts(item: dict) -> tuple[Decimal, int, int]:
    """Read and validate quantity, unit price and line discount of an item."""
    quantity = parse_quantity(item["quantity"])
    unit_price = int(item["unit_price"])
    line_discount_amount = int(item.get("discount_amount", 0) or 0)
    if unit_price <= 0:
        raise ValueError("Recurring line item unit_price must be greater than 0")
    if quantity > MAX_LINE_QUANTITY:
        raise ValueError(
            f"Recurring line item quantity ({quantity:f}) exceeds the maximum "
            f"of {MAX_LINE_QUANTITY:,}"
        )
    if line_discount_amount < 0:
        raise ValueError("Recurring line item discount_amount cannot be negative")
    return quantity, unit_price, line_discount_amount


def _apply_order_discount(total_amount: int, discount_amount: int) -> int:
    """Validate and subtract the order-level discount from the total."""
    if discount_amount < 0:
        raise ValueError("Recurring cash out discount_amount cannot be negative")
    if discount_amount > total_amount:
        raise ValueError(
            "Recurring cash out discount_amount cannot exceed remaining total after line discounts"
        )
    return total_amount - discount_amount


def _validate_split_configuration(
    split_type: str,
    participant_ids: list[str],
    custom_amounts: dict[str, int] | None,
    percentages: dict[str, int] | None,
) -> None:
    """Validate the split configuration for one recurring line item."""
    participant_keys = set(participant_ids)

    if split_type == "custom":
        _validate_custom_split(custom_amounts, participant_keys)

    if split_type == "percentage":
        _validate_percentage_split(percentages, participant_keys)


def _validate_custom_split(
    custom_amounts: dict[str, int] | None, participant_keys: set[str]
) -> None:
    """Ensure custom split amounts cover exactly the selected participants."""
    if set((custom_amounts or {}).keys()) != participant_keys:
        raise ValueError(
            "Custom split amounts must be provided for each selected participant"
        )


def _validate_percentage_split(
    percentages: dict[str, int] | None, participant_keys: set[str]
) -> None:
    """Ensure percentages cover exactly the selected participants and total 100%."""
    if set((percentages or {}).keys()) != participant_keys:
        raise ValueError("Percentages must be provided for each selected participant")
    total_pct = sum((percentages or {}).values())
    if total_pct != 100:
        raise ValueError(f"Percentages must sum to 100: got {total_pct}")


def _normalize_participant_slots(
    item: dict, split_type: str, participant_ids: list[str]
) -> dict[str, int] | None:
    """Normalize and validate the slot map of one recurring line item.

    Slots weight an equal split only. The map is keyed by the canonical
    member-id string so the stored template stays JSON-safe and the cash-out
    executor can look it up without re-parsing keys.
    """
    raw_slots = item.get("participant_slots")
    if raw_slots is None:
        return None
    if not isinstance(raw_slots, dict):
        raise ValueError("participant_slots must map participant ids to slot counts")

    validate_participant_slots(
        raw_slots,
        split_type=split_type,
        participant_ids=[uuid.UUID(member_id) for member_id in participant_ids],
    )
    return normalize_split_values(raw_slots)


def _calculate_weekly_next_run(value: str, now: datetime) -> datetime:
    """Calculate the next run date for a weekly cron pattern."""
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


def _clamp_day(year: int, month: int, day_of_month: int) -> int:
    """Clamp a 1-31 day of month to the last day of ``month``."""
    return min(day_of_month, monthrange(year, month)[1])


def _advance_to_next_month(next_run: datetime, day_of_month: int) -> datetime:
    """Move ``next_run`` into the following month, clamping to its last day."""
    if next_run.month == 12:
        year, month = next_run.year + 1, 1
    else:
        year, month = next_run.year, next_run.month + 1
    return next_run.replace(
        year=year, month=month, day=_clamp_day(year, month, day_of_month)
    )


def _calculate_monthly_next_run(value: str, now: datetime) -> datetime:
    """Calculate the next run date for a monthly cron pattern."""
    # Value is day of month (1-31)
    try:
        day_of_month = int(value)
    except ValueError:
        raise ValueError(f"Invalid day for monthly pattern: {value}")

    if day_of_month < 1 or day_of_month > 31:
        raise ValueError(f"Day of month must be between 1 and 31, got: {day_of_month}")

    # Resolve a real (year, month, day) before touching ``now``: replacing
    # day=31 on a 30-day month raises, so clamp to the month's last day first.
    next_run = now.replace(
        day=_clamp_day(now.year, now.month, day_of_month),
        hour=9,
        minute=0,
        second=0,
        microsecond=0,
    )

    # If this day has already passed this month, move to next month
    if next_run <= now:
        next_run = _advance_to_next_month(next_run, day_of_month)

    return next_run


class RecurringPermissionDenied(ValueError):
    """The actor may not manage this recurring cash out (HTTP 403)."""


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
        discount_amount: int = 0,
    ) -> RecurringCashOut:
        """Create a new recurring cash out."""
        if not line_items:
            raise ValueError("At least one recurring line item is required")

        next_run = self._calculate_next_run(cron_pattern)
        serialized_line_items, total_amount = self._serialize_line_items(
            line_items, discount_amount
        )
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
            discount_amount=discount_amount,
            line_items=serialized_line_items,
            cron_pattern=cron_pattern,
            next_run=next_run,
            is_active=True,
        )
        self.session.add(recurring)
        await self.session.flush()

        await log_activity(
            self.session,
            tenant_id,
            created_by,
            "created",
            "recurring_cash_out",
            recurring.id,
        )
        return recurring

    async def get(
        self, tenant_id: uuid.UUID, recurring_id: uuid.UUID
    ) -> RecurringCashOut | None:
        """Get a recurring cash out by ID."""
        stmt = select(RecurringCashOut).where(
            RecurringCashOut.id == recurring_id, RecurringCashOut.tenant_id == tenant_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list(
        self,
        tenant_id: uuid.UUID,
        category: str | None = None,
        is_active: bool | None = None,
        title_search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[RecurringCashOut], int]:
        """List recurring cash outs for a tenant with optional filters."""
        stmt = select(RecurringCashOut).where(RecurringCashOut.tenant_id == tenant_id)

        if category:
            stmt = stmt.where(RecurringCashOut.category == category)
        if is_active is not None:
            stmt = stmt.where(RecurringCashOut.is_active == is_active)
        if title_search:
            stmt = stmt.where(RecurringCashOut.title.ilike(f"%{title_search}%"))

        # Get total count
        from sqlalchemy import func

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.session.execute(count_stmt)
        total_count = total.scalar_one()

        stmt = stmt.order_by(
            RecurringCashOut.created_at.desc(), RecurringCashOut.id.desc()
        )
        stmt = stmt.limit(page_size).offset((page - 1) * page_size)
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total_count

    async def list_due(self) -> list[RecurringCashOut]:
        """List all active recurring cash outs that are due for execution."""
        now = now_utc()
        # Handle SQLite naive datetimes by ensuring aware comparison
        # In a real PostgreSQL app, this is handled by the DB driver.
        stmt = select(RecurringCashOut).where(
            RecurringCashOut.is_active, RecurringCashOut.next_run <= now
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def run_all_due(self) -> tuple[int, int]:
        """Run all due recurring expenses. Returns (success_count, fail_count).

        Each item runs inside its own savepoint: a failure rolls that item
        back completely (cash out, line items, notifications), so no half-run
        cycle can be committed with an unchanged ``next_run``.
        """
        due_items = await self.list_due()
        success = 0
        failed = 0

        for item in due_items:
            try:
                async with self.session.begin_nested():
                    await self.execute(item.tenant_id, item.id)
                success += 1
            except Exception as e:
                logger.error(f"Failed to execute recurring expense {item.id}: {str(e)}")
                failed += 1

        await self.session.commit()
        return success, failed

    async def _require_creator_or_staff(
        self, recurring: RecurringCashOut, actor_id: uuid.UUID | None
    ) -> None:
        """Allow the creator or an active staff member; system runs pass ``None``."""
        if actor_id is None or recurring.created_by == actor_id:
            return
        actor = await self.session.get(TenantMember, actor_id)
        if (
            actor is None
            or actor.tenant_id != recurring.tenant_id
            or actor.archived_at is not None
            or not is_staff(actor.role)
        ):
            raise RecurringPermissionDenied(
                "Only the creator or an admin/owner can modify this recurring cash out"
            )

    async def toggle(
        self, tenant_id: uuid.UUID, recurring_id: uuid.UUID, actor_id: uuid.UUID
    ) -> RecurringCashOut:
        """Toggle pause/resume on a recurring cash out."""
        recurring = await self.get(tenant_id, recurring_id)
        if not recurring:
            raise ValueError(f"Recurring cash out {recurring_id} not found")
        await self._require_creator_or_staff(recurring, actor_id)

        recurring.is_active = not recurring.is_active
        await self.session.flush()

        await log_activity(
            self.session,
            tenant_id,
            actor_id,
            "updated",
            "recurring_cash_out",
            recurring.id,
            changes={"is_active": recurring.is_active},
        )
        return recurring

    async def update(
        self,
        tenant_id: uuid.UUID,
        recurring_id: uuid.UUID,
        actor_id: uuid.UUID,
        **kwargs,
    ) -> RecurringCashOut:
        """Update a recurring cash out."""
        recurring = await self.get(tenant_id, recurring_id)
        if not recurring:
            raise ValueError(f"Recurring cash out {recurring_id} not found")
        await self._require_creator_or_staff(recurring, actor_id)

        self._apply_scalar_updates(recurring, kwargs)
        await self._apply_line_items(recurring, kwargs)
        if kwargs.get("total_amount") is not None and not (
            kwargs.get("line_items") is not None
        ):
            await self._apply_total_amount_update(recurring, kwargs["total_amount"])
        self._apply_cron_update(recurring, kwargs)

        await self.session.flush()

        await log_activity(
            self.session,
            tenant_id,
            actor_id,
            "updated",
            "recurring_cash_out",
            recurring.id,
        )
        return recurring

    def _apply_scalar_updates(self, recurring: RecurringCashOut, kwargs: dict) -> None:
        """Copy the plain scalar fields present in ``kwargs`` onto the row."""
        _copy_present_fields(recurring, kwargs, ["title", "cron_pattern"])
        _copy_present_fields(
            recurring,
            kwargs,
            ["paid_by", "category", "total_amount", "discount_amount"],
        )

    async def _apply_line_items(
        self, recurring: RecurringCashOut, kwargs: dict
    ) -> None:
        """Re-serialize the line items (and total) when they changed."""
        if "line_items" in kwargs and kwargs["line_items"] is not None:
            await self._validate_tenant_members(
                recurring.tenant_id,
                {recurring.paid_by, *self._collect_member_ids(kwargs["line_items"])},
            )
            recurring.line_items, recurring.total_amount = self._serialize_line_items(
                kwargs["line_items"], recurring.discount_amount
            )
        elif "discount_amount" in kwargs and kwargs["discount_amount"] is not None:
            items = await self._normalize_stored_items(
                recurring,
                json.loads(recurring.line_items),
            )
            recurring.line_items, recurring.total_amount = self._serialize_line_items(
                items,
                recurring.discount_amount,
            )

    async def _apply_total_amount_update(
        self, recurring: RecurringCashOut, new_total: int
    ) -> None:
        """Rewrite stored line items so the template total equals ``new_total``."""
        if new_total <= 0:
            raise ValueError("Recurring cash out total_amount must be greater than 0")
        items = await self._normalize_stored_items(
            recurring, json.loads(recurring.line_items)
        )
        pre_discount = new_total + recurring.discount_amount
        if pre_discount <= 0:
            raise ValueError(
                "Recurring cash out discount_amount cannot exceed the total"
            )
        if not items:
            items = [
                {
                    "description": recurring.title,
                    "quantity": 1,
                    "unit_price": pre_discount,
                    "discount_amount": 0,
                    "split_type": "equal",
                    "participant_ids": [
                        str(member_id)
                        for member_id in await self._fallback_participant_ids(recurring)
                    ],
                }
            ]
        if len(items) == 1:
            item = dict(items[0])
            line_discount = int(item.get("discount_amount", 0) or 0)
            item["quantity"] = 1
            item["unit_price"] = pre_discount + line_discount
            items = [item]
        else:
            weights: list[int] = []
            for item in items:
                quantity = parse_quantity(item.get("quantity", 1))
                subtotal = round(line_subtotal(quantity, int(item["unit_price"])))
                weights.append(
                    max(subtotal - int(item.get("discount_amount", 0) or 0), 0)
                )
            total_weight = sum(weights)
            if total_weight <= 0:
                weights = [1] * len(items)
                total_weight = len(items)
            if pre_discount < len(items):
                raise ValueError(
                    "total_amount is too small for the number of recurring line items"
                )
            allocated: list[int] = []
            remaining = pre_discount
            for index, weight in enumerate(weights):
                if index == len(weights) - 1:
                    target = remaining
                else:
                    target = pre_discount * weight // total_weight
                    if target < 1:
                        target = 1
                    if target > remaining - (len(weights) - index - 1):
                        target = remaining - (len(weights) - index - 1)
                allocated.append(target)
                remaining -= target
            rewritten: list[dict] = []
            for item, target in zip(items, allocated):
                row = dict(item)
                line_discount = int(row.get("discount_amount", 0) or 0)
                row["quantity"] = 1
                row["unit_price"] = target + line_discount
                rewritten.append(row)
            items = rewritten
        recurring.line_items, recurring.total_amount = self._serialize_line_items(
            items, recurring.discount_amount
        )

    async def _normalize_stored_items(
        self, recurring: RecurringCashOut, items: list[dict]
    ) -> list[dict]:
        """Convert legacy name-based stored items to the canonical ID shape."""
        if not any("participant_ids" not in item for item in items):
            return [dict(item) for item in items]
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == recurring.tenant_id,
            TenantMember.archived_at.is_(None),
        )
        members = list((await self.session.execute(stmt)).scalars().all())
        by_name = {member.name: str(member.id) for member in members}
        active_ids = [str(member.id) for member in members]
        fallback = [mid for mid in active_ids if mid != str(recurring.paid_by)]
        if not fallback:
            fallback = [str(recurring.paid_by)]
        normalized: list[dict] = []
        for item in items:
            row = dict(item)
            raw_names = row.pop("participant_names", None)
            if "participant_ids" in row and row["participant_ids"]:
                ids = [str(pid) for pid in row["participant_ids"]]
            else:
                names = raw_names or []
                ids = [by_name[name] for name in names if name in by_name]
                if not ids:
                    ids = list(fallback)
            row["participant_ids"] = ids
            if raw_names:
                row["participant_names"] = list(raw_names)
            for key in ("custom_amounts", "percentages", "participant_slots"):
                mapping = row.get(key)
                if mapping:
                    row[key] = {
                        by_name.get(str(k), str(k)): value
                        for k, value in mapping.items()
                    }
            normalized.append(row)
        return normalized

    async def _fallback_participant_ids(self, recurring: RecurringCashOut) -> list[str]:
        stmt = select(TenantMember.id).where(
            TenantMember.tenant_id == recurring.tenant_id,
            TenantMember.archived_at.is_(None),
        )
        ids = [str(mid) for mid in (await self.session.execute(stmt)).scalars().all()]
        others = [mid for mid in ids if mid != str(recurring.paid_by)]
        return others or [str(recurring.paid_by)]

    def _apply_cron_update(self, recurring: RecurringCashOut, kwargs: dict) -> None:
        """Recompute ``next_run`` when the cron pattern changed."""
        if "cron_pattern" in kwargs and kwargs["cron_pattern"] is not None:
            recurring.next_run = self._calculate_next_run(kwargs["cron_pattern"])

    async def delete(
        self, tenant_id: uuid.UUID, recurring_id: uuid.UUID, actor_id: uuid.UUID
    ) -> bool:
        """Delete a recurring cash out."""
        recurring = await self.get(tenant_id, recurring_id)
        if not recurring:
            return False
        await self._require_creator_or_staff(recurring, actor_id)

        await self.session.delete(recurring)
        await self.session.flush()

        await log_activity(
            self.session,
            tenant_id,
            actor_id,
            "deleted",
            "recurring_cash_out",
            recurring_id,
        )
        return True

    async def execute(
        self,
        tenant_id: uuid.UUID,
        recurring_id: uuid.UUID,
        actor_id: uuid.UUID | None = None,
    ) -> CashOut:
        """Execute a recurring cash out now.

        Args:
            tenant_id: Tenant UUID
            recurring_id: Recurring cash out UUID
            actor_id: Optional member UUID who manually triggered this.
                     None if triggered by system cron.
        """
        recurring = await self.get(tenant_id, recurring_id)
        if not recurring:
            raise ValueError(f"Recurring cash out {recurring_id} not found")
        await self._require_creator_or_staff(recurring, actor_id)

        if not recurring.is_active:
            raise ValueError("Cannot execute inactive recurring cash out")

        line_items = json.loads(recurring.line_items)
        normalized_items = await self._normalize_stored_items(recurring, line_items)
        if normalized_items != line_items:
            recurring.line_items = json.dumps(normalized_items)
            line_items = normalized_items

        # Resolve the next run before creating the cash out: an invalid cron
        # pattern must not leave a created expense behind with an unchanged
        # next_run (which would duplicate the cycle on the next tick).
        next_run = self._calculate_next_run(recurring.cron_pattern)

        # We need a CashOutService to perform the actual creation
        service = new_cash_out_service(self.session)

        # Create the cash out
        # Note: CashOutService.create will handle balance logic if we close it
        cash_out = await service.create(
            tenant_id=tenant_id,
            created_by=recurring.created_by,
            paid_by=recurring.paid_by,
            title=f"{recurring.title} (Recurring {now_utc().strftime('%Y-%m-%d')})",
            category=recurring.category,
            line_items_data=line_items,
            discount_amount=recurring.discount_amount,
        )

        # Update next_run
        recurring.next_run = next_run
        await self.session.flush()

        await log_activity(
            self.session,
            tenant_id,
            actor_id or recurring.created_by,  # Log system runs as created_by
            "executed",
            "recurring_cash_out",
            recurring.id,
            changes={"cash_out_id": str(cash_out.id)},
        )

        return cash_out

    def _serialize_line_items(
        self, line_items: list[dict], discount_amount: int = 0
    ) -> tuple[str, int]:
        """Serialize recurring line item templates and compute total amount."""
        serialized_items: list[dict] = []
        total_amount = 0

        for item in line_items:
            serialized_item, amount = self._build_line_item(item)
            serialized_items.append(serialized_item)
            total_amount += amount

        total_amount = _apply_order_discount(total_amount, discount_amount)

        return json.dumps(serialized_items), total_amount

    def _build_line_item(self, item: dict) -> tuple[dict, int]:
        """Build the serialized representation of one recurring line item."""
        participant_ids = _normalize_participant_ids(item)
        quantity, unit_price, line_discount_amount = _read_line_amounts(item)

        subtotal_amount = line_subtotal(quantity, unit_price)
        if line_discount_amount > subtotal_amount:
            raise ValueError(
                "Recurring line item discount_amount cannot exceed line subtotal"
            )

        amount = subtotal_amount - line_discount_amount
        split_type = normalize_split_type(
            item.get("split_type"), self._split_strategies
        )
        custom_amounts = normalize_split_values(item.get("custom_amounts"))
        percentages = normalize_split_values(item.get("percentages"))
        _validate_split_configuration(
            split_type,
            participant_ids,
            custom_amounts,
            percentages,
        )
        participant_slots = _normalize_participant_slots(
            item, split_type, participant_ids
        )
        return (
            {
                "description": item["description"],
                "quantity": float(quantity),
                "unit_price": unit_price,
                "discount_amount": line_discount_amount,
                "amount": amount,
                "split_type": split_type,
                "participant_ids": participant_ids,
                "custom_amounts": custom_amounts,
                "percentages": percentages,
                "participant_slots": participant_slots,
            },
            amount,
        )

    def _deserialize_line_items(self, payload: str) -> list[dict]:
        """Deserialize recurring line items for cash-out execution."""
        return [
            {
                "description": item["description"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "discount_amount": item.get("discount_amount", 0),
                "split_type": item.get("split_type", "equal"),
                "participant_ids": [
                    uuid.UUID(member_id) for member_id in item["participant_ids"]
                ],
                "custom_amounts": item.get("custom_amounts"),
                "percentages": item.get("percentages"),
                "participant_slots": item.get("participant_slots"),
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
        now = now_utc()
        parts = cron_pattern.split(":")

        if len(parts) != 2:
            raise ValueError(f"Invalid cron_pattern: {cron_pattern}")

        frequency, value = parts

        if frequency == "weekly":
            return _calculate_weekly_next_run(value, now)
        if frequency == "monthly":
            return _calculate_monthly_next_run(value, now)
        raise ValueError(f"Invalid frequency in cron_pattern: {frequency}")
