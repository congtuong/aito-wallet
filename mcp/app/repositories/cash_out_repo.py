"""CashOut repository with tenant-specific operations."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit, CashOutParticipant
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.repositories.base import SQLAlchemyRepository
from app.services.balance import recalculate


class CashOutRepo(SQLAlchemyRepository):
    """Repository for CashOut model."""

    def __init__(self, session: AsyncSession):
        super().__init__(CashOut, session)

    async def list_by_tenant(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        category: str | None = None,
    ) -> list[CashOut]:
        """List cash outs for a tenant with optional filters."""
        stmt = select(CashOut).where(CashOut.tenant_id == tenant_id)

        if status:
            stmt = stmt.where(CashOut.status == status)
        if category:
            stmt = stmt.where(CashOut.category == category)

        stmt = stmt.order_by(CashOut.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_with_participants(
        self,
        tenant_id: uuid.UUID,
        created_by: uuid.UUID,
        paid_by: uuid.UUID,
        title: str,
        category: str,
        total_amount: int,
        split_type: str,
        participant_shares: dict[uuid.UUID, int],
        notes: str | None = None,
    ) -> CashOut:
        """Create a cash out with participants."""
        cash_out = CashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=title,
            category=category,
            total_amount=total_amount,
            split_type=split_type,
            status="open",
            notes=notes,
        )
        self.session.add(cash_out)
        await self.session.flush()

        # Create participants
        for member_id, share_amount in participant_shares.items():
            participant = CashOutParticipant(
                cash_out_id=cash_out.id,
                member_id=member_id,
                share_amount=share_amount,
            )
            self.session.add(participant)

        await self.session.flush()
        return cash_out

    async def create_with_line_items(
        self,
        tenant_id: uuid.UUID,
        created_by: uuid.UUID,
        paid_by: uuid.UUID,
        title: str | None,
        category: str,
        line_items_data: list[dict],
        participant_shares: dict[uuid.UUID, int],
        notes: str | None = None,
    ) -> CashOut:
        """Create a cash out with line items and participants."""
        # Calculate amounts and total
        total_amount = 0
        processed_items = []
        for i, item in enumerate(line_items_data):
            amount = item['quantity'] * item['unit_price']
            total_amount += amount
            processed_items.append({
                'description': item['description'],
                'quantity': item['quantity'],
                'unit_price': item['unit_price'],
                'amount': amount,
                'split_type': item['split_type'],
                'participant_shares': item['participant_shares'],
                'sort_order': i,
            })

        # Auto-generate title
        effective_title = title or (line_items_data[0]['description'] if line_items_data else 'Untitled')

        # Create cash out
        cash_out = CashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=effective_title,
            category=category,
            total_amount=total_amount,
            split_type="line_item",
            status="open",
            notes=notes,
        )
        self.session.add(cash_out)
        await self.session.flush()

        # Create line items
        for item_data in processed_items:
            line_item = CashOutLineItem(
                cash_out_id=cash_out.id,
                description=item_data['description'],
                quantity=item_data['quantity'],
                unit_price=item_data['unit_price'],
                amount=item_data['amount'],
                split_type=item_data['split_type'],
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

        # Create aggregate participants for balance closing logic
        for member_id, share_amount in participant_shares.items():
            participant = CashOutParticipant(
                cash_out_id=cash_out.id,
                member_id=member_id,
                share_amount=share_amount,
            )
            self.session.add(participant)

        await self.session.flush()
        return cash_out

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
        # Get cash out with participants
        stmt = select(CashOut).where(CashOut.id == cash_out_id)
        result = await self.session.execute(stmt)
        cash_out = result.scalar_one_or_none()

        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        # Verify tenant_id matches if provided
        if tenant_id is not None and cash_out.tenant_id != tenant_id:
            raise ValueError("Expense not found or access denied.")

        if cash_out.status != "open":
            raise ValueError(f"Cannot close cash out with status: {cash_out.status}")

        # Get participants
        part_stmt = select(CashOutParticipant).where(
            CashOutParticipant.cash_out_id == cash_out_id
        )
        part_result = await self.session.execute(part_stmt)
        participants = list(part_result.scalars().all())

        # Get payer
        payer_stmt = select(TenantMember).where(TenantMember.id == cash_out.paid_by)
        payer_result = await self.session.execute(payer_stmt)
        payer = payer_result.scalar_one_or_none()

        if not payer:
            raise ValueError(f"Payer not found: {cash_out.paid_by}")

        # Create settlement transfers for each participant (excluding payer)
        for participant in participants:
            if participant.member_id == cash_out.paid_by:
                continue

            # Create pending settlement transfer from participant to payer
            transfer = Transfer(
                tenant_id=cash_out.tenant_id,
                cash_out_id=cash_out.id,
                from_member_id=participant.member_id,
                to_member_id=cash_out.paid_by,
                amount=participant.share_amount,
                description=f"Settlement for {cash_out.title}",
                created_by=cash_out.created_by,
                status="pending",
                settlement_method="manual",
            )
            self.session.add(transfer)

        cash_out.status = "closed"
        cash_out.closed_at = datetime.now(timezone.utc)

        await self.session.flush()

        # Recalculate balances for all affected members (payer + all participants)
        affected_member_ids = {cash_out.paid_by}
        affected_member_ids.update(p.member_id for p in participants)

        for member_id in affected_member_ids:
            await recalculate(self.session, member_id)

        return cash_out
