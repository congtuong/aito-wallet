import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.services.members.balance import recalculate


class TransferService:
    """Service for managing money transfers between members."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        tenant_id: uuid.UUID,
        from_id: uuid.UUID,
        to_id: uuid.UUID,
        amount: int,
        description: str | None = None,
        created_by: uuid.UUID | None = None,
    ) -> Transfer:
        """
        Create a new transfer between members.

        Updates both members' balances to reflect the transfer.
        - Sender gets credit (+amount) for sending money
        - Receiver gets debit (-amount) for receiving money

        Args:
            tenant_id: Tenant UUID
            from_id: Sender member UUID
            to_id: Receiver member UUID
            amount: Amount to transfer
            description: Optional description
            created_by: Member UUID who created the transfer

        Returns:
            Created Transfer instance

        Raises:
            ValueError: If from_id == to_id (cannot transfer to oneself)
        """
        if from_id == to_id:
            raise ValueError("Cannot transfer to oneself")

        transfer = Transfer(
            tenant_id=tenant_id,
            from_member_id=from_id,
            to_member_id=to_id,
            amount=amount,
            description=description,
            created_by=created_by or from_id,
        )
        self.session.add(transfer)
        await self.session.flush()

        # Update both members' balances
        await recalculate(self.session, from_id)
        await recalculate(self.session, to_id)

        return transfer

    async def delete(self, transfer_id: uuid.UUID) -> bool:
        """
        Delete a transfer and reverse balance changes.

        Args:
            transfer_id: Transfer UUID

        Returns:
            True if deleted, False if not found
        """
        transfer = await self.session.get(Transfer, transfer_id)
        if not transfer:
            return False

        from_id = transfer.from_member_id
        to_id = transfer.to_member_id

        await self.session.delete(transfer)
        await self.session.flush()

        # Recalculate balances to reverse the transfer effect
        await recalculate(self.session, from_id)
        await recalculate(self.session, to_id)

        return True

    async def list(self, tenant_id: uuid.UUID) -> list[Transfer]:
        """
        List all transfers for a tenant.

        Args:
            tenant_id: Tenant UUID

        Returns:
            List of Transfer instances
        """
        stmt = select(Transfer).where(Transfer.tenant_id == tenant_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
