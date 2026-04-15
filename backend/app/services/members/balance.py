import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from app.models.payment import Payment
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer


async def recalculate(session: AsyncSession, member_id: uuid.UUID) -> int:
    """
    Recalculate a member's balance from scratch.

    Balance formula:
    + SUM(verified payments)
    + SUM(closed cash_outs.total_amount where paid_by=member)
    - SUM(closed cash_out_line_splits.share_amount where member_id)
    + SUM(transfers to member) - SUM(transfers from member)

    Args:
        session: Database session
        member_id: Member UUID

    Returns:
        New balance amount
    """
    # Sum of verified payments
    payments_stmt = select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.member_id == member_id, Payment.status == "verified"
    )
    payments_result = await session.execute(payments_stmt)
    payments_total = payments_result.scalar() or 0

    # Sum of cash outs where member was the payer (they get credit for total amount)
    cash_outs_paid_stmt = select(
        func.coalesce(func.sum(CashOut.total_amount), 0)
    ).where(CashOut.paid_by == member_id, CashOut.status == "closed")
    cash_outs_paid_result = await session.execute(cash_outs_paid_stmt)
    cash_outs_paid_total = cash_outs_paid_result.scalar() or 0

    # Sum of member's shares in closed cash outs (they owe this)
    shares_stmt = (
        select(func.coalesce(func.sum(CashOutLineSplit.share_amount), 0))
        .join(
            CashOutLineItem,
            CashOutLineSplit.cash_out_line_item_id == CashOutLineItem.id,
        )
        .join(CashOut, CashOutLineItem.cash_out_id == CashOut.id)
        .where(CashOutLineSplit.member_id == member_id, CashOut.status == "closed")
    )
    shares_result = await session.execute(shares_stmt)
    shares_total = shares_result.scalar() or 0

    # Sum of transfers TO member (they received money, so they owe it back)
    transfers_received_stmt = select(func.coalesce(func.sum(Transfer.amount), 0)).where(
        Transfer.to_member_id == member_id
    )
    transfers_received_result = await session.execute(transfers_received_stmt)
    transfers_received_total = transfers_received_result.scalar() or 0

    # Sum of transfers FROM member (they sent money, so they get credit)
    transfers_sent_stmt = select(func.coalesce(func.sum(Transfer.amount), 0)).where(
        Transfer.from_member_id == member_id
    )
    transfers_sent_result = await session.execute(transfers_sent_stmt)
    transfers_sent_total = transfers_sent_result.scalar() or 0

    # Calculate balance
    balance = (
        payments_total
        + cash_outs_paid_total
        - shares_total
        - transfers_received_total
        + transfers_sent_total
    )

    # Update member's balance
    member = await session.get(TenantMember, member_id)
    if member:
        member.balance = balance
        await session.flush()

    return balance
