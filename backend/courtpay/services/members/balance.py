import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer


async def recalculate(session: AsyncSession, member_id: uuid.UUID) -> int:
    """
    Recalculate a member's balance from scratch.

    Balance formula:
    + SUM(completed topup transfers to member, from_member_id IS NULL)
    + SUM(remaining_amount of pending/progressing/partially_paid settlement
          transfers to member, from_member_id IS NOT NULL)
    - SUM(remaining_amount of pending/progressing/partially_paid transfers from member)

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

    # Pending/progressing/partially_paid settlements received (from_member_id IS NOT NULL)
    received_stmt = select(
        func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0)
    ).where(
        Transfer.to_member_id == member_id,
        Transfer.from_member_id.isnot(None),
        Transfer.status.in_(["pending", "progressing", "partially_paid"]),
    )
    received_result = await session.execute(received_stmt)
    received_total = received_result.scalar() or 0

    # Pending/progressing/partially_paid settlements sent
    sent_stmt = select(
        func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0)
    ).where(
        Transfer.from_member_id == member_id,
        Transfer.status.in_(["pending", "progressing", "partially_paid"]),
    )
    sent_result = await session.execute(sent_stmt)
    sent_total = sent_result.scalar() or 0

    balance = topup_total + received_total - sent_total

    member = await session.get(TenantMember, member_id)
    if member:
        member.balance = balance
        await session.flush()

    return balance


async def remaining_debt(session: AsyncSession, member_id: uuid.UUID) -> int:
    """Total remaining amount this member still owes across pending/partial debts."""
    stmt = select(
        func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0)
    ).where(
        Transfer.from_member_id == member_id,
        Transfer.from_member_id.isnot(None),
        Transfer.status.in_(["pending", "progressing", "partially_paid"]),
    )
    result = await session.execute(stmt)
    return result.scalar() or 0


async def incoming_credit(session: AsyncSession, member_id: uuid.UUID) -> int:
    """Gross outstanding amount other members owe this member.

    Unlike ``credit``, this is not netted against what the member owes and is
    not clamped, so the owner/admin credit chart can list every person with a
    receivable.
    """
    stmt = select(
        func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0)
    ).where(
        Transfer.to_member_id == member_id,
        Transfer.from_member_id.isnot(None),
        Transfer.status.in_(["pending", "progressing", "partially_paid"]),
    )
    return (await session.execute(stmt)).scalar() or 0


async def credit(session: AsyncSession, member_id: uuid.UUID) -> int:
    """Net credit available to this member (positive balance)."""
    balance = await recalculate(session, member_id)
    return max(balance, 0)
