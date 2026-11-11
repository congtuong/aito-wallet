"""Transfer repository with tenant-specific operations."""
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.repositories.base import SQLAlchemyRepository
from courtpay_mcp.services.balance import recalculate


class TransferRepo(SQLAlchemyRepository):
    """Repository for Transfer model."""

    def __init__(self, session: AsyncSession):
        super().__init__(Transfer, session)

    async def list_by_tenant(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        from_member_id: uuid.UUID | None = None,
        to_member_id: uuid.UUID | None = None,
    ) -> list[Transfer]:
        """List transfers for a tenant with optional filters."""
        stmt = select(Transfer).where(Transfer.tenant_id == tenant_id)

        if status:
            stmt = stmt.where(Transfer.status == status)
        if from_member_id:
            stmt = stmt.where(Transfer.from_member_id == from_member_id)
        if to_member_id:
            stmt = stmt.where(Transfer.to_member_id == to_member_id)

        stmt = stmt.order_by(Transfer.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_and_update_balances(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
        amount: int,
        description: str | None = None,
        created_by: uuid.UUID | None = None,
        status: str = "pending",
    ) -> Transfer:
        """Create a transfer and update both member balances using recalculate.

        Defaults to ``pending``: a member recording a debt must not create a
        record that already looks settled. Only the receiver (or an admin)
        completes it.
        """
        if amount <= 0:
            raise ValueError("Transfer amount must be greater than 0")

        # Get members
        from_stmt = select(TenantMember).where(TenantMember.id == from_member_id)
        from_result = await self.session.execute(from_stmt)
        from_member = from_result.scalar_one_or_none()

        to_stmt = select(TenantMember).where(TenantMember.id == to_member_id)
        to_result = await self.session.execute(to_stmt)
        to_member = to_result.scalar_one_or_none()

        if not from_member or not to_member:
            raise ValueError("One or both members not found")
        for member in (from_member, to_member):
            if member.tenant_id != tenant_id:
                raise ValueError("Member not found in this tenant")
            if member.archived_at is not None:
                raise ValueError("Cannot transfer to or from an archived member")

        transfer = Transfer(
            tenant_id=tenant_id,
            from_member_id=from_member_id,
            to_member_id=to_member_id,
            amount=amount,
            description=description,
            created_by=created_by or from_member_id,
            status=status,
        )
        self.session.add(transfer)
        await self.session.flush()

        # Recalculate balances for both members
        await recalculate(self.session, from_member_id)
        await recalculate(self.session, to_member_id)

        return transfer
