import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cash_out import CashOut, CashOutLineItem, CashOutParticipant
from app.models.tenant_member import TenantMember
from app.services.cash_outs.custom_split import CustomSplit
from app.services.cash_outs.equal_split import EqualSplit
from app.services.cash_outs.percentage_split import PercentageSplit
from app.services.cash_outs.protocols import SplitStrategy


class CashOutService:
    """Service for managing cash outs."""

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
        title: str | None,
        category: str,
        line_items_data: list[dict],
        split_type: str,
        participant_ids: list[uuid.UUID],
        custom_splits: dict[str, int] | None = None,
        notes: str | None = None,
    ) -> CashOut:
        """Create a new cash out with line items, participants and calculated shares."""
        # Validate paid_by is in participants
        if paid_by not in participant_ids:
            raise ValueError("paid_by must be a participant")

        if not line_items_data:
            raise ValueError("At least one line item is required")

        # Calculate line item amounts and total
        total = 0
        processed_items = []
        for i, item in enumerate(line_items_data):
            amount = item["quantity"] * item["unit_price"]
            total += amount
            processed_items.append(
                {
                    "description": item["description"],
                    "quantity": item["quantity"],
                    "unit_price": item["unit_price"],
                    "amount": amount,
                    "sort_order": i,
                }
            )

        # Auto-generate title from first line item
        effective_title = title or line_items_data[0]["description"]

        # Get the strategy
        strategy = self._strategies.get(split_type)
        if not strategy:
            raise ValueError(f"Unknown split_type: {split_type}")

        # Calculate shares
        config = None
        if split_type == "custom" and custom_splits:
            config = {"amounts": custom_splits}
        elif split_type == "percentage" and custom_splits:
            config = {"percentages": custom_splits}

        participant_id_strs = [str(pid) for pid in participant_ids]
        shares = strategy.calculate(total, participant_id_strs, config)

        # Create cash out
        cash_out = CashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=effective_title,
            category=category,
            total_amount=total,
            split_type=split_type,
            status="open",
            notes=notes,
        )
        self.session.add(cash_out)
        await self.session.flush()

        # Create line items and collect them
        created_line_items: list[CashOutLineItem] = []
        for item_data in processed_items:
            line_item = CashOutLineItem(
                cash_out_id=cash_out.id,
                description=item_data["description"],
                quantity=item_data["quantity"],
                unit_price=item_data["unit_price"],
                amount=item_data["amount"],
                sort_order=item_data["sort_order"],
            )
            self.session.add(line_item)
            created_line_items.append(line_item)

        # Create participants
        created_participants: list[CashOutParticipant] = []
        for pid in participant_ids:
            participant = CashOutParticipant(
                cash_out_id=cash_out.id,
                member_id=pid,
                share_amount=shares[str(pid)],
            )
            self.session.add(participant)
            created_participants.append(participant)

        await self.session.flush()

        # Refresh to load line_items relationship for async serialization
        await self.session.refresh(cash_out, ["line_items"])
        return cash_out

    async def close(self, cash_out_id: uuid.UUID) -> CashOut:
        """Close a cash out and update member balances."""
        # Get cash out with participants
        cash_out = await self._get_with_participants(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        if cash_out.status != "open":
            raise ValueError(f"Cannot close cash out with status: {cash_out.status}")

        # Get payer member
        payer_stmt = select(TenantMember).where(TenantMember.id == cash_out.paid_by)
        payer_result = await self.session.execute(payer_stmt)
        payer = payer_result.scalar_one_or_none()
        if not payer:
            raise ValueError(f"Payer member not found: {cash_out.paid_by}")

        # Update balances
        # Payer gets: total - their_share (they paid total, owe their share)
        payer_share = next(
            (
                p.share_amount
                for p in cash_out.participants
                if p.member_id == cash_out.paid_by
            ),
            0,
        )
        payer.balance += cash_out.total_amount - payer_share

        # Other participants just owe their share
        for participant in cash_out.participants:
            if participant.member_id != cash_out.paid_by:
                member_stmt = select(TenantMember).where(
                    TenantMember.id == participant.member_id
                )
                member_result = await self.session.execute(member_stmt)
                member = member_result.scalar_one_or_none()
                if member:
                    member.balance -= participant.share_amount

        # Update cash out status
        cash_out.status = "closed"
        cash_out.closed_at = datetime.now(timezone.utc)

        await self.session.flush()
        return cash_out

    async def cancel(self, cash_out_id: uuid.UUID) -> CashOut:
        """Cancel a closed cash out and reverse balance changes."""
        cash_out = await self._get_with_participants(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        if cash_out.status != "closed":
            raise ValueError(
                f"Can only cancel closed cash outs, got: {cash_out.status}"
            )

        # Reverse balance changes
        payer_share = next(
            (
                p.share_amount
                for p in cash_out.participants
                if p.member_id == cash_out.paid_by
            ),
            0,
        )

        # Reverse payer balance
        payer_stmt = select(TenantMember).where(TenantMember.id == cash_out.paid_by)
        payer_result = await self.session.execute(payer_stmt)
        payer = payer_result.scalar_one_or_none()
        if payer:
            payer.balance -= cash_out.total_amount - payer_share

        # Reverse other participants
        for participant in cash_out.participants:
            if participant.member_id != cash_out.paid_by:
                member_stmt = select(TenantMember).where(
                    TenantMember.id == participant.member_id
                )
                member_result = await self.session.execute(member_stmt)
                member = member_result.scalar_one_or_none()
                if member:
                    member.balance += participant.share_amount

        cash_out.status = "cancelled"

        await self.session.flush()
        return cash_out

    async def update(self, cash_out_id: uuid.UUID, **kwargs) -> CashOut:
        """Update a cash out (only if open)."""
        cash_out = await self.get(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        if cash_out.status != "open":
            raise ValueError("Cannot edit cash out that is not open")

        # Allow updating title, notes only
        for key in ["title", "notes"]:
            if key in kwargs and kwargs[key] is not None:
                setattr(cash_out, key, kwargs[key])

        await self.session.flush()
        return cash_out

    async def delete(self, cash_out_id: uuid.UUID) -> bool:
        """Delete a cash out (only if open)."""
        cash_out = await self.get(cash_out_id)
        if not cash_out:
            return False

        if cash_out.status != "open":
            raise ValueError("Cannot delete cash out that is not open")

        # Delete participants first
        stmt = select(CashOutParticipant).where(
            CashOutParticipant.cash_out_id == cash_out_id
        )
        result = await self.session.execute(stmt)
        for participant in result.scalars().all():
            await self.session.delete(participant)

        # Delete cash out
        await self.session.delete(cash_out)
        await self.session.flush()
        return True

    async def get(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out by ID."""
        stmt = select(CashOut).where(CashOut.id == cash_out_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_participants(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out with its participants."""
        return await self._get_with_participants(cash_out_id)

    async def _get_with_participants(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out with participants and line items (internal method)."""
        stmt = select(CashOut).where(CashOut.id == cash_out_id)
        result = await self.session.execute(stmt)
        cash_out = result.scalar_one_or_none()

        if cash_out:
            # Load participants (no relationship defined, set dynamically)
            part_stmt = select(CashOutParticipant).where(
                CashOutParticipant.cash_out_id == cash_out_id
            )
            part_result = await self.session.execute(part_stmt)
            cash_out.participants = list(part_result.scalars().all())

            # Load line items via relationship refresh
            await self.session.refresh(cash_out, ["line_items"])

        return cash_out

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
            .options(selectinload(CashOut.line_items))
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
