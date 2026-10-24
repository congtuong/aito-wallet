"""CashOut repository with tenant-specific operations."""

import uuid
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.repositories.base import SQLAlchemyRepository
from courtpay_mcp.services.balance import recalculate


class CashOutRepo(SQLAlchemyRepository):
    """Repository for CashOut model."""

    def __init__(self, session: AsyncSession):
        super().__init__(CashOut, session)

    async def list_by_tenant(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        category: str | None = None,
        title_search: str | None = None,
        paid_by: uuid.UUID | None = None,
    ) -> list[CashOut]:
        """List cash outs for a tenant with optional filters."""
        stmt = select(CashOut).where(CashOut.tenant_id == tenant_id)

        if status:
            stmt = stmt.where(CashOut.status == status)
        if category:
            stmt = stmt.where(CashOut.category == category)
        if title_search:
            stmt = stmt.where(CashOut.title.ilike(f"%{title_search}%"))
        if paid_by:
            stmt = stmt.where(CashOut.paid_by == paid_by)

        stmt = stmt.order_by(CashOut.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    def _process_line_items(self, line_items_data: list[dict]) -> tuple[list[dict], int]:
        """Normalize the raw line items and total their amounts."""
        total_amount = 0
        processed_items = []
        for i, item in enumerate(line_items_data):
            amount = item.get('amount', item['quantity'] * item['unit_price'])
            line_discount_amount = int(item.get('discount_amount', 0) or 0)
            total_amount += amount
            processed_items.append({
                'description': item['description'],
                'quantity': item['quantity'],
                'unit_price': item['unit_price'],
                'discount_amount': line_discount_amount,
                'amount': amount,
                'participant_shares': item['participant_shares'],
                'sort_order': i,
            })
        return processed_items, total_amount

    def _validate_cash_out_discount(self, discount_amount: int, total_amount: int) -> None:
        """The cash-out discount must be non-negative and within the total."""
        if discount_amount < 0:
            raise ValueError("Cash out discount_amount cannot be negative")
        if discount_amount > total_amount:
            raise ValueError(
                "Cash out discount_amount cannot exceed remaining total after line discounts"
            )

    async def _add_line_item(
        self, cash_out: CashOut, item_data: dict
    ) -> CashOutLineItem:
        """Create one line item and its participant splits."""
        line_item = CashOutLineItem(
            cash_out_id=cash_out.id,
            description=item_data['description'],
            quantity=item_data['quantity'],
            unit_price=item_data['unit_price'],
            discount_amount=item_data['discount_amount'],
            amount=item_data['amount'],
            sort_order=item_data['sort_order'],
        )
        self.session.add(line_item)
        await self.session.flush()

        for member_id, share_amount in item_data['participant_shares'].items():
            self.session.add(
                CashOutLineSplit(
                    cash_out_line_item_id=line_item.id,
                    member_id=member_id,
                    share_amount=share_amount,
                )
            )
        return line_item

    async def create_with_line_items(
        self,
        tenant_id: uuid.UUID,
        created_by: uuid.UUID,
        paid_by: uuid.UUID,
        title: str | None,
        category: str,
        line_items_data: list[dict],
        notes: str | None = None,
        discount_amount: int = 0,
    ) -> CashOut:
        """Create a cash out with line items and line splits."""
        processed_items, total_amount = self._process_line_items(line_items_data)

        self._validate_cash_out_discount(discount_amount, total_amount)

        total_amount -= discount_amount

        # Auto-generate title
        effective_title = title or (line_items_data[0]['description'] if line_items_data else 'Untitled')

        cash_out = CashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=effective_title,
            category=category,
            total_amount=total_amount,
            discount_amount=discount_amount,
            status="open",
            notes=notes,
        )
        self.session.add(cash_out)
        await self.session.flush()

        for item_data in processed_items:
            await self._add_line_item(cash_out, item_data)

        await self.session.flush()
        return cash_out

    async def update_payer(
        self, cash_out_id: uuid.UUID, new_payer_id: uuid.UUID, tenant_id: uuid.UUID | None = None
    ) -> CashOut:
        """Update the member who paid a cash out.

        Args:
            cash_out_id: CashOut UUID
            new_payer_id: New payer (TenantMember UUID)
            tenant_id: Optional tenant UUID for authorization

        Returns:
            The updated CashOut

        Raises:
            ValueError: If cash out not found, wrong status, or tenant mismatch
        """
        stmt = select(CashOut).where(CashOut.id == cash_out_id)
        result = await self.session.execute(stmt)
        cash_out = result.scalar_one_or_none()

        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        # Verify tenant_id matches
        if cash_out.tenant_id != tenant_id:
            raise ValueError("Expense not found or access denied.")

        if cash_out.status != "open":
            raise ValueError(f"Cannot update payer of cash out with status: {cash_out.status}")

        payer_stmt = select(TenantMember).where(TenantMember.id == new_payer_id)
        payer_result = await self.session.execute(payer_stmt)
        payer = payer_result.scalar_one_or_none()

        if not payer:
            raise ValueError(f"Payer not found: {new_payer_id}")

        cash_out.paid_by = new_payer_id
        await self.session.flush()

        return cash_out

    async def _load_closable_cash_out(
        self, cash_out_id: uuid.UUID, tenant_id: uuid.UUID | None
    ) -> CashOut:
        """Load the cash out and check it may be closed."""
        stmt = select(CashOut).where(CashOut.id == cash_out_id)
        result = await self.session.execute(stmt)
        cash_out = result.scalar_one_or_none()

        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        # Verify tenant_id matches
        if cash_out.tenant_id != tenant_id:
            raise ValueError("Expense not found or access denied.")

        if cash_out.status != "open":
            raise ValueError(f"Cannot close cash out with status: {cash_out.status}")

        return cash_out

    async def _load_line_splits(
        self, cash_out_id: uuid.UUID
    ) -> tuple[dict[uuid.UUID, int], dict[uuid.UUID, list[uuid.UUID]]]:
        """The per-member share totals and split ids of the cash out."""
        split_stmt = (
            select(CashOutLineSplit)
            .join(CashOutLineItem, CashOutLineItem.id == CashOutLineSplit.cash_out_line_item_id)
            .where(CashOutLineItem.cash_out_id == cash_out_id)
        )
        split_result = await self.session.execute(split_stmt)
        line_splits = list(split_result.scalars().all())

        member_totals: dict[uuid.UUID, int] = defaultdict(int)
        member_split_ids: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
        for split in line_splits:
            member_totals[split.member_id] += split.share_amount
            member_split_ids[split.member_id].append(split.id)

        return member_totals, member_split_ids

    def _add_settlement_transfers(
        self,
        cash_out: CashOut,
        member_totals: dict[uuid.UUID, int],
        member_split_ids: dict[uuid.UUID, list[uuid.UUID]],
    ) -> None:
        """Create one pending transfer per participant other than the payer."""
        for member_id, share_amount in member_totals.items():
            if member_id == cash_out.paid_by:
                continue

            split_ids = member_split_ids[member_id]
            transfer = Transfer(
                tenant_id=cash_out.tenant_id,
                cash_out_id=cash_out.id,
                from_member_id=member_id,
                to_member_id=cash_out.paid_by,
                amount=share_amount,
                description=f"Settlement for {cash_out.title}",
                created_by=cash_out.created_by,
                status="pending",
                split_id=split_ids[0] if split_ids else None,
            )
            self.session.add(transfer)

    async def close_and_update_balances(
        self, cash_out_id: uuid.UUID, tenant_id: uuid.UUID | None = None
    ) -> CashOut:
        """Close a cash out and update member balances.

        Creates settlement transfers and recalculates balances.

        Args:
            cash_out_id: CashOut UUID
            tenant_id: Optional tenant UUID for authorization

        Returns:
            The closed CashOut

        Raises:
            ValueError: If cash out not found, wrong status, or tenant mismatch
        """
        cash_out = await self._load_closable_cash_out(cash_out_id, tenant_id)

        member_totals, member_split_ids = await self._load_line_splits(cash_out_id)

        # Get payer
        payer_stmt = select(TenantMember).where(TenantMember.id == cash_out.paid_by)
        payer_result = await self.session.execute(payer_stmt)
        payer = payer_result.scalar_one_or_none()

        if not payer:
            raise ValueError(f"Payer not found: {cash_out.paid_by}")

        self._add_settlement_transfers(cash_out, member_totals, member_split_ids)

        cash_out.status = "closed"
        cash_out.closed_at = datetime.now(timezone.utc)

        await self.session.flush()

        affected_member_ids = {cash_out.paid_by}
        affected_member_ids.update(member_totals.keys())

        for member_id in affected_member_ids:
            await recalculate(self.session, member_id)

        return cash_out
