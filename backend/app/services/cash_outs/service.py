from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from app.models.tenant_member import TenantMember
from app.services.cash_outs.custom_split import CustomSplit
from app.services.cash_outs.equal_split import EqualSplit
from app.services.cash_outs.percentage_split import PercentageSplit
from app.services.cash_outs.protocols import SplitStrategy
from app.services.members.balance import recalculate


class CashOutService:
    """Service for managing cash outs."""

    _split_strategies: dict[str, SplitStrategy] = {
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
        title: str | None,
        category: str,
        line_items_data: list[dict],
        notes: str | None = None,
    ) -> CashOut:
        """Create a new cash out with line items and per-line equal splits."""
        if not line_items_data:
            raise ValueError("At least one line item is required")

        processed_items = self._prepare_line_items(line_items_data)
        all_member_ids = {paid_by}
        for item in processed_items:
            all_member_ids.update(item["participant_ids"])

        await self._validate_tenant_members(tenant_id, all_member_ids)
        total_amount = sum(item["amount"] for item in processed_items)
        effective_title = title or processed_items[0]["description"]

        cash_out = CashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=effective_title,
            category=category,
            total_amount=total_amount,
            status="open",
            notes=notes,
        )
        self.session.add(cash_out)
        await self.session.flush()

        for item in processed_items:
            line_item = CashOutLineItem(
                cash_out_id=cash_out.id,
                description=item["description"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                amount=item["amount"],
                sort_order=item["sort_order"],
            )
            self.session.add(line_item)
            await self.session.flush()

            line_shares = self._calculate_line_shares(item)
            for participant_id in item["participant_ids"]:
                self.session.add(
                    CashOutLineSplit(
                        cash_out_line_item_id=line_item.id,
                        member_id=participant_id,
                        share_amount=line_shares[str(participant_id)],
                    )
                )

        await self.session.flush()
        return await self._get_with_details(cash_out.id)

    async def close(self, cash_out_id: uuid.UUID) -> CashOut:
        """Close a cash out and recalculate affected member balances."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status != "open":
            raise ValueError(f"Cannot close cash out with status: {cash_out.status}")

        cash_out.status = "closed"
        cash_out.closed_at = datetime.now(timezone.utc)
        await self.session.flush()

        for member_id in self._get_affected_member_ids(cash_out):
            await recalculate(self.session, member_id)

        return cash_out

    async def cancel(self, cash_out_id: uuid.UUID) -> CashOut:
        """Cancel a closed cash out and recalculate affected member balances."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status != "closed":
            raise ValueError(
                f"Can only cancel closed cash outs, got: {cash_out.status}"
            )

        cash_out.status = "cancelled"
        await self.session.flush()

        for member_id in self._get_affected_member_ids(cash_out):
            await recalculate(self.session, member_id)

        return cash_out

    async def update(self, cash_out_id: uuid.UUID, **kwargs) -> CashOut:
        """Update a cash out (only if open)."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status != "open":
            raise ValueError("Cannot edit cash out that is not open")

        # Update basic fields
        for key in ["title", "notes", "category", "paid_by"]:
            if key in kwargs and kwargs[key] is not None:
                setattr(cash_out, key, kwargs[key])

        # If line items or paid_by changed, we need to validate and potentially rebuild
        if "line_items_data" in kwargs:
            processed_items = self._prepare_line_items(kwargs["line_items_data"])

            # Validate all participants (including paid_by)
            all_participant_ids = {cash_out.paid_by}
            for item in processed_items:
                all_participant_ids.update(item["participant_ids"])
            await self._validate_tenant_members(cash_out.tenant_id, all_participant_ids)

            # Rebuild line items and splits
            # SQLAlchemy delete-orphan will handle deleting existing line_items and their splits
            cash_out.line_items = []
            await self.session.flush()

            for item in processed_items:
                line_item = CashOutLineItem(
                    description=item["description"],
                    quantity=item["quantity"],
                    unit_price=item["unit_price"],
                    amount=item["amount"],
                    sort_order=item["sort_order"],
                )
                cash_out.line_items.append(line_item)

                line_shares = self._calculate_line_shares(item)
                for participant_id in item["participant_ids"]:
                    split = CashOutLineSplit(
                        member_id=participant_id,
                        share_amount=line_shares[str(participant_id)],
                    )
                    line_item.splits.append(split)

            cash_out.total_amount = sum(item["amount"] for item in processed_items)

        elif "paid_by" in kwargs:
            # If only paid_by changed, still need to validate it
            await self._validate_tenant_members(cash_out.tenant_id, {cash_out.paid_by})

        await self.session.flush()
        return await self._get_with_details(cash_out.id)

    async def delete(self, cash_out_id: uuid.UUID) -> bool:
        """Delete a cash out (only if open)."""
        cash_out = await self.get(cash_out_id)
        if not cash_out:
            return False
        if cash_out.status != "open":
            raise ValueError("Cannot delete cash out that is not open")

        await self.session.delete(cash_out)
        await self.session.flush()
        return True

    async def get(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out by ID."""
        stmt = select(CashOut).where(CashOut.id == cash_out_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_participants(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out with line items and line-level splits."""
        return await self._get_with_details(cash_out_id)

    def get_member_shares(self, cash_out: CashOut) -> list[dict[str, uuid.UUID | int]]:
        """Return derived cash-out member shares."""
        shares: dict[uuid.UUID, int] = {}
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                shares[split.member_id] = (
                    shares.get(split.member_id, 0) + split.share_amount
                )

        return [
            {
                "cash_out_id": cash_out.id,
                "member_id": member_id,
                "share_amount": amount,
            }
            for member_id, amount in sorted(
                shares.items(), key=lambda item: str(item[0])
            )
        ]

    async def _get_with_details(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out with nested line items and split rows."""
        stmt = (
            select(CashOut)
            .where(CashOut.id == cash_out_id)
            .options(
                selectinload(CashOut.line_items).selectinload(CashOutLineItem.splits)
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        category: str | None = None,
        paid_by: uuid.UUID | None = None,
    ) -> list[CashOut]:
        """List cash outs with optional filters."""
        stmt = (
            select(CashOut)
            .where(CashOut.tenant_id == tenant_id)
            .options(
                selectinload(CashOut.line_items).selectinload(CashOutLineItem.splits)
            )
        )

        if status:
            stmt = stmt.where(CashOut.status == status)
        if category:
            stmt = stmt.where(CashOut.category == category)
        if paid_by:
            stmt = stmt.where(CashOut.paid_by == paid_by)

        stmt = stmt.order_by(CashOut.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    def _prepare_line_items(self, line_items_data: list[dict]) -> list[dict]:
        """Normalize line item payloads and compute derived amounts."""
        processed_items: list[dict] = []
        for index, item in enumerate(line_items_data):
            participant_ids = [
                uuid.UUID(str(participant_id))
                for participant_id in item["participant_ids"]
            ]
            if not participant_ids:
                raise ValueError("Each line item must have at least one participant")
            if len(set(participant_ids)) != len(participant_ids):
                raise ValueError(
                    "Duplicate participants are not allowed within a line item"
                )

            quantity = int(item["quantity"])
            unit_price = int(item["unit_price"])
            if quantity <= 0:
                raise ValueError("Line item quantity must be greater than 0")
            if unit_price <= 0:
                raise ValueError("Line item unit_price must be greater than 0")

            processed_items.append(
                {
                    "description": item["description"],
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "amount": quantity * unit_price,
                    "split_type": self._normalize_split_type(item.get("split_type")),
                    "participant_ids": participant_ids,
                    "custom_amounts": self._normalize_split_values(
                        item.get("custom_amounts")
                    ),
                    "percentages": self._normalize_split_values(
                        item.get("percentages")
                    ),
                    "sort_order": index,
                }
            )

            self._validate_split_configuration(processed_items[-1])

        return processed_items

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

    def _validate_split_configuration(self, item: dict) -> None:
        participant_keys = {
            str(participant_id) for participant_id in item["participant_ids"]
        }
        split_type = item["split_type"]

        if split_type == "custom":
            custom_amounts = item["custom_amounts"] or {}
            if set(custom_amounts) != participant_keys:
                raise ValueError(
                    "Custom split amounts must be provided for each selected participant"
                )
            if any(amount < 0 for amount in custom_amounts.values()):
                raise ValueError("Custom split amounts cannot be negative")

        if split_type == "percentage":
            percentages = item["percentages"] or {}
            if set(percentages) != participant_keys:
                raise ValueError(
                    "Percentages must be provided for each selected participant"
                )
            if any(percentage < 0 for percentage in percentages.values()):
                raise ValueError("Percentages cannot be negative")

    def _calculate_line_shares(self, item: dict) -> dict[str, int]:
        participant_ids = [
            str(participant_id) for participant_id in item["participant_ids"]
        ]
        split_type = item["split_type"]
        strategy = self._split_strategies[split_type]
        config = None

        if split_type == "custom":
            config = {"amounts": item["custom_amounts"]}
        elif split_type == "percentage":
            config = {"percentages": item["percentages"]}

        return strategy.calculate(item["amount"], participant_ids, config)

    async def _validate_tenant_members(
        self, tenant_id: uuid.UUID, member_ids: set[uuid.UUID]
    ) -> None:
        """Ensure all referenced members exist in the tenant."""
        if not member_ids:
            raise ValueError("At least one member must be assigned to the cash out")

        stmt = select(TenantMember.id).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.id.in_(member_ids),
        )
        result = await self.session.execute(stmt)
        found_ids = set(result.scalars().all())
        if found_ids != member_ids:
            raise ValueError("One or more cash out members do not belong to the tenant")

    def _get_affected_member_ids(self, cash_out: CashOut) -> list[uuid.UUID]:
        """Return all members whose balance depends on this cash out."""
        member_ids = {cash_out.paid_by}
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                member_ids.add(split.member_id)
        return list(member_ids)
