"""Cancelling and deleting an expense.

Withdrawing an open expense, and removing one outright.
"""
from __future__ import annotations

from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._authorization import is_tenant_admin, require_active_member
from courtpay_mcp.tools._response import ok
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any
import uuid
from courtpay_mcp.tools._expense_update import _cancel_pending_transfers
from courtpay_mcp.tools._expense_members import _collect_affected_member_ids, _recalculate_member_balances

async def _authorize_expense_cancel(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
) -> None:
    """RBAC guard: only an admin/owner may cancel a closed expense."""
    if not requester_member_id:
        return
    denial = "Access denied: only admins or owners can cancel expenses."
    requester_member = await require_active_member(
        MemberRepo(db), tenant_uuid, requester_member_id, denial
    )
    if not is_tenant_admin(requester_member, tenant_uuid):
        raise ValueError(denial)

async def _assert_no_completed_cancellation_transfers(
    db: AsyncSession,
    cash_out_uuid: uuid.UUID,
) -> None:
    """Raise if any settlement transfer of the expense is already completed."""
    from sqlalchemy import select
    from courtpay_mcp.models.transfer import Transfer

    completed_stmt = select(Transfer).where(
        Transfer.cash_out_id == cash_out_uuid,
        Transfer.status == "completed",
    )
    completed_result = await db.execute(completed_stmt)
    completed_transfers = list(completed_result.scalars().all())

    if completed_transfers:
        raise ValueError(
            f"Cannot cancel: {len(completed_transfers)} settlement transfer(s) are already completed. "
            "Reject them first before cancelling."
        )

async def cancel_expense(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Cancel a closed expense and reverse all settlement transfers.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with cancelled expense data
    """
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    repo = CashOutRepo(db)
    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: only admin/owner can cancel a closed expense
    await _authorize_expense_cancel(db, tenant_uuid, requester_member_id)

    if cash_out.status != "closed":
        raise ValueError(f"Can only cancel closed expenses. Current status: {cash_out.status}")

    # Check if any settlement transfers are completed
    await _assert_no_completed_cancellation_transfers(db, cash_out_uuid)

    from sqlalchemy import select
    from courtpay_mcp.models.transfer import Transfer

    linked_transfers = list(
        (
            await db.execute(
                select(Transfer).where(Transfer.cash_out_id == cash_out_uuid)
            )
        )
        .scalars()
        .all()
    )

    # Cancel all pending transfers
    await _cancel_pending_transfers(db, cash_out_uuid)

    cash_out.status = "cancelled"
    await db.flush()

    from courtpay_mcp.services.notifications import (
        cancel_settlements_for_transfers,
        reconcile_pair_settlement,
        revoke_for_target,
    )

    await cancel_settlements_for_transfers(db, linked_transfers)
    seen_pairs: set[tuple] = set()
    for transfer in linked_transfers:
        pair = (transfer.from_member_id, transfer.to_member_id)
        if pair in seen_pairs or transfer.from_member_id is None:
            continue
        seen_pairs.add(pair)
        await reconcile_pair_settlement(
            db,
            tenant_uuid,
            transfer.from_member_id,
            transfer.to_member_id,
        )
    await revoke_for_target(db, "cash_out", cash_out_uuid)

    # Recalculate balances for all affected members
    affected_ids = await _collect_affected_member_ids(db, cash_out, cash_out_uuid)
    await _recalculate_member_balances(db, affected_ids)

    await db.commit()
    return ok(
        "Expense cancelled",
        {
            "cash_out_id": str(cash_out.id),
            "status": "cancelled",
        },
    )

async def _authorize_expense_delete(
    db: AsyncSession,
    cash_out,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
) -> None:
    """RBAC guard: only the creator or an admin/owner may delete an expense."""
    if not requester_member_id:
        return
    denial = "Access denied: only the creator or admins/owners can delete this expense."
    requester_member = await require_active_member(
        MemberRepo(db), tenant_uuid, requester_member_id, denial
    )
    if cash_out.created_by == requester_member.id:
        return
    if not is_tenant_admin(requester_member, tenant_uuid):
        raise ValueError(denial)

async def _delete_expense_rows(db: AsyncSession, cash_out_uuid: uuid.UUID) -> None:
    """Delete the cash out, its line items and their splits."""
    from sqlalchemy import select, delete as sa_delete
    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit

    li_stmt = select(CashOutLineItem.id).where(CashOutLineItem.cash_out_id == cash_out_uuid)
    li_result = await db.execute(li_stmt)
    li_ids = [row[0] for row in li_result.all()]

    if li_ids:
        await db.execute(sa_delete(CashOutLineSplit).where(CashOutLineSplit.cash_out_line_item_id.in_(li_ids)))
    await db.execute(sa_delete(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out_uuid))
    await db.execute(sa_delete(CashOut).where(CashOut.id == cash_out_uuid))

async def delete_expense(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Delete an open (unfinalized) expense.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict confirming deletion
    """
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    repo = CashOutRepo(db)
    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: only the creator or admin/owner can delete an open expense
    await _authorize_expense_delete(db, cash_out, tenant_uuid, requester_member_id)

    if cash_out.status not in ("pending_approval", "open"):
        raise ValueError(
            f"Can only delete pending expenses. Current status: {cash_out.status}"
        )

    # Collect the affected members before the rows (and their transfers) are gone
    affected_ids = await _collect_affected_member_ids(db, cash_out, cash_out_uuid)

    from sqlalchemy import select
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.services.notifications import (
        cancel_settlements_for_transfers,
        reconcile_pair_settlement,
        revoke_for_target,
    )

    linked_transfers = list(
        (
            await db.execute(
                select(Transfer).where(Transfer.cash_out_id == cash_out_uuid)
            )
        )
        .scalars()
        .all()
    )
    await cancel_settlements_for_transfers(db, linked_transfers)
    await revoke_for_target(db, "cash_out", cash_out_uuid)

    # Delete splits -> line items -> cash out (cascade)
    await _delete_expense_rows(db, cash_out_uuid)

    seen_pairs: set[tuple] = set()
    for transfer in linked_transfers:
        pair = (transfer.from_member_id, transfer.to_member_id)
        if pair in seen_pairs or transfer.from_member_id is None:
            continue
        seen_pairs.add(pair)
        await reconcile_pair_settlement(
            db,
            tenant_uuid,
            transfer.from_member_id,
            transfer.to_member_id,
        )

    # Recalculate the balance of every affected member
    await _recalculate_member_balances(db, affected_ids)

    await db.commit()
    return ok(
        "Expense deleted",
        {
            "cash_out_id": cash_out_id,
            "deleted": True,
        },
    )
