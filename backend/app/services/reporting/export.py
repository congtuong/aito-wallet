"""CSV export functionality for reporting.

This module provides utilities to export tenant data to CSV format.
"""

import csv
import uuid
from io import StringIO

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.payment import Payment
from app.models.cash_out import CashOut
from app.models.transfer import Transfer
from app.models.tenant_member import TenantMember


async def export_to_csv(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    format: str = "csv",
) -> str:
    """Export tenant data to CSV format.

    Args:
        db: Database session
        tenant_id: Tenant to export data for
        format: Export format (currently only "csv" supported)

    Returns:
        CSV string with all tenant data

    Raises:
        ValueError: If format is not supported
    """
    if format.lower() != "csv":
        raise ValueError(f"Unsupported format: {format}")

    output = StringIO()
    writer = csv.writer(output)

    # Write headers
    writer.writerow(
        ["Type", "Date", "From/Member", "To/Created By", "Amount", "Description"]
    )

    # Export payments
    stmt_payments = (
        select(Payment, TenantMember)
        .join(TenantMember, Payment.member_id == TenantMember.id)
        .where(Payment.tenant_id == tenant_id)
    )
    result_payments = await db.execute(stmt_payments)

    for payment, member in result_payments.all():
        created_date = (
            payment.created_at.strftime("%Y-%m-%d %H:%M:%S")
            if payment.created_at
            else ""
        )
        writer.writerow(
            [
                "Payment",
                created_date,
                member.name,
                payment.source,
                payment.amount,
                payment.description or "",
            ]
        )

    # Export cash outs
    stmt_cash_outs = (
        select(CashOut, TenantMember)
        .join(TenantMember, CashOut.paid_by == TenantMember.id)
        .where(CashOut.tenant_id == tenant_id)
    )
    result_cash_outs = await db.execute(stmt_cash_outs)

    for cash_out, payer in result_cash_outs.all():
        created_date = (
            cash_out.created_at.strftime("%Y-%m-%d %H:%M:%S")
            if cash_out.created_at
            else ""
        )
        writer.writerow(
            [
                "CashOut",
                created_date,
                payer.name,
                cash_out.created_by,
                cash_out.total_amount,
                f"{cash_out.title} ({cash_out.category})",
            ]
        )

    # Export transfers
    from sqlalchemy.orm import aliased

    FromMember = aliased(TenantMember)
    ToMember = aliased(TenantMember)

    stmt_transfers = (
        select(Transfer, FromMember, ToMember)
        .join(FromMember, Transfer.from_member_id == FromMember.id)
        .join(ToMember, Transfer.to_member_id == ToMember.id)
        .where(Transfer.tenant_id == tenant_id)
    )
    result_transfers = await db.execute(stmt_transfers)

    for transfer, from_member, to_member in result_transfers:
        created_date = (
            transfer.created_at.strftime("%Y-%m-%d %H:%M:%S")
            if transfer.created_at
            else ""
        )
        writer.writerow(
            [
                "Transfer",
                created_date,
                from_member.name,
                to_member.name if to_member else "",
                transfer.amount,
                transfer.description or "",
            ]
        )

    return output.getvalue()
