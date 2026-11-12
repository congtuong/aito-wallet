"""CSV export functionality for reporting.

This module provides utilities to export tenant data to CSV format.
"""

import csv
import uuid
from io import StringIO

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from courtpay.models.cash_out import CashOut
from courtpay.models.transfer import Transfer
from courtpay.models.tenant_member import TenantMember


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

    # Export topups (Transfers with from_member_id IS NULL)
    ToMember = aliased(TenantMember)

    await _write_topup_rows(writer, db, tenant_id, ToMember)
    await _write_cash_out_rows(writer, db, tenant_id)
    await _write_transfer_rows(writer, db, tenant_id, ToMember)

    return output.getvalue()


def _format_created_date(created_at) -> str:
    """Render a timestamp for the CSV ``Date`` column."""
    if created_at:
        return created_at.strftime("%Y-%m-%d %H:%M:%S")
    return ""


_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _csv_text(value) -> str:
    """Neutralise a spreadsheet formula in a free-text cell.

    ``csv.writer`` quotes a field but does not stop a leading ``=`` from
    being evaluated when the file is opened in Excel or Sheets, so a member
    could name an expense ``=HYPERLINK(...)`` and have the admin's
    spreadsheet run it. A leading apostrophe keeps the text literal.
    """
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_PREFIXES):
        return "'" + text
    return text


async def _write_topup_rows(
    writer,
    db: AsyncSession,
    tenant_id: uuid.UUID,
    ToMember,
) -> None:
    """Write topup rows (Transfers with from_member_id IS NULL)."""
    stmt_topups = (
        select(Transfer, ToMember)
        .join(ToMember, Transfer.to_member_id == ToMember.id)
        .where(Transfer.tenant_id == tenant_id, Transfer.from_member_id.is_(None))
    )
    result_topups = await db.execute(stmt_topups)

    for transfer, to_member in result_topups.all():
        writer.writerow(
            [
                "Topup",
                _format_created_date(transfer.created_at),
                _csv_text(to_member.name),
                _csv_text(transfer.settlement_method or ""),
                transfer.amount,
                _csv_text(transfer.description or ""),
            ]
        )


async def _write_cash_out_rows(
    writer,
    db: AsyncSession,
    tenant_id: uuid.UUID,
) -> None:
    """Write cash-out rows."""
    stmt_cash_outs = (
        select(CashOut, TenantMember)
        .join(TenantMember, CashOut.paid_by == TenantMember.id)
        .where(CashOut.tenant_id == tenant_id)
    )
    result_cash_outs = await db.execute(stmt_cash_outs)

    for cash_out, payer in result_cash_outs.all():
        writer.writerow(
            [
                "CashOut",
                _format_created_date(cash_out.created_at),
                _csv_text(payer.name),
                _csv_text(cash_out.created_by),
                cash_out.total_amount,
                _csv_text(f"{cash_out.title} ({cash_out.category})"),
            ]
        )


async def _write_transfer_rows(
    writer,
    db: AsyncSession,
    tenant_id: uuid.UUID,
    ToMember,
) -> None:
    """Write transfer rows (member-to-member only, from_member_id IS NOT NULL)."""
    FromMember = aliased(TenantMember)

    stmt_transfers = (
        select(Transfer, FromMember, ToMember)
        .join(FromMember, Transfer.from_member_id == FromMember.id)
        .join(ToMember, Transfer.to_member_id == ToMember.id)
        .where(Transfer.tenant_id == tenant_id, Transfer.from_member_id.is_not(None))
    )
    result_transfers = await db.execute(stmt_transfers)

    for transfer, from_member, to_member in result_transfers:
        writer.writerow(
            [
                "Transfer",
                _format_created_date(transfer.created_at),
                _csv_text(from_member.name),
                _csv_text(to_member.name if to_member else ""),
                transfer.amount,
                _csv_text(transfer.description or ""),
            ]
        )
