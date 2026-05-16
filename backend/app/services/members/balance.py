import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer


async def recalculate(session: AsyncSession, member_id: uuid.UUID) -> int:
    """
    Recalculate a member's balance from scratch.

    Balance formula:
    + SUM(completed topup transfers to member, from_member_id IS NULL)
    + SUM(pending/progressing settlement transfers to member, from_member_id IS NOT NULL)
    - SUM(pending/progressing transfers from member)

    Args:
        session: Database session
        member_id: Member UUID

    Returns:
        New balance amount
    """
    # Topup credits (from_member_id IS NULL, status = completed)
    topup_stmt = select(func.coalesce(func.sum(Transfer.amount), 0)).where(
        Transfer.to_member_id == member_id,
        Transfer.from_member_id.is_(None),
        Transfer.status == "completed",
    )
    topup_result = await session.execute(topup_stmt)
    topup_total = topup_result.scalar() or 0

    # Pending/progressing settlements received (from_member_id IS NOT NULL)
    received_stmt = select(func.coalesce(func.sum(Transfer.amount), 0)).where(
        Transfer.to_member_id == member_id,
        Transfer.from_member_id.isnot(None),
        Transfer.status.in_(["pending", "progressing"]),
    )
    received_result = await session.execute(received_stmt)
    received_total = received_result.scalar() or 0

    # Pending/progressing settlements sent
    sent_stmt = select(func.coalesce(func.sum(Transfer.amount), 0)).where(
        Transfer.from_member_id == member_id,
        Transfer.status.in_(["pending", "progressing"]),
    )
    sent_result = await session.execute(sent_stmt)
    sent_total = sent_result.scalar() or 0

    balance = topup_total + received_total - sent_total

    member = await session.get(TenantMember, member_id)
    if member:
        member.balance = balance
        await session.flush()

    return balance
