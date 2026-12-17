"""Updating an expense.

Changing the payer, the details, or reopening a closed expense.
"""
from __future__ import annotations

from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._authorization import is_tenant_admin, require_active_member
from courtpay_mcp.tools._response import ok
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any
import uuid
from courtpay_mcp.tools._expense_members import _collect_affected_member_ids, _recalculate_member_balances, _resolve_member

async def _load_expense_for_payer_update(
    cash_out_repo: CashOutRepo,
    tenant_uuid: uuid.UUID,
    cash_out_uuid: uuid.UUID,
):
    """Load the expense and check that it belongs to the tenant."""
    cash_out = await cash_out_repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")
    return cash_out

async def _authorize_expense_payer_update(
    db: AsyncSession,
    cash_out,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
) -> None:
    """RBAC guard: only the creator or an admin/owner may change the payer."""
    if not requester_member_id:
        return
    requester_member = await require_active_member(
        MemberRepo(db), tenant_uuid, requester_member_id
    )
    if cash_out.created_by == requester_member.id:
        return
    if not is_tenant_admin(requester_member, tenant_uuid):
        raise ValueError("Access denied: only the creator or admins/owners can update the payer.")

async def update_expense_payer(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    new_paid_by_name: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Change the member who paid for an open expense.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        new_paid_by_name: Name or ID of the newly assigned payer
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with updated payer info
    """
    repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    # Security check: only the creator or admin/owner can update the payer of an open expense
    if requester_member_id:
        cash_out = await _load_expense_for_payer_update(
            cash_out_repo, tenant_uuid, cash_out_uuid
        )
        await _authorize_expense_payer_update(
            db, cash_out, tenant_uuid, requester_member_id
        )

    # Resolve the new payer member
    new_payer = await _resolve_member(repo, tenant_uuid, new_paid_by_name)
    if not new_payer:
        raise ValueError(f"New payer '{new_paid_by_name}' not found.")

    try:
        cash_out = await cash_out_repo.update_payer(cash_out_uuid, new_payer.id, tenant_uuid)
        from courtpay_mcp.services.notifications import notify_cash_out_terms_changed

        await notify_cash_out_terms_changed(db, cash_out)
        await db.commit()
    except ValueError:
        await db.rollback()
        raise

    return ok(
        "Payer updated",
        {
            "cash_out_id": str(cash_out.id),
            "new_paid_by_name": new_payer.name,
        },
    )

async def reopen_expense(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Reopen a closed or cancelled expense back to open status for editing.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with reopened expense info
    """
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    repo = CashOutRepo(db)
    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: creator, payer, or admin/owner
    await _authorize_expense_reopen(db, cash_out, tenant_uuid, requester_member_id)

    if cash_out.status not in ("closed", "cancelled"):
        raise ValueError(f"Can only reopen closed or cancelled expenses. Current status: {cash_out.status}")

    # Check if any settlement transfers are already completed
    await _assert_no_completed_transfers(db, cash_out_uuid)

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

    # Cancel all pending transfers to reverse outstanding debts
    await _cancel_pending_transfers(db, cash_out_uuid)

    from sqlalchemy import delete as sa_delete
    from courtpay_mcp.models.cash_out import CashOutApproval

    await db.execute(
        sa_delete(CashOutApproval).where(CashOutApproval.cash_out_id == cash_out_uuid)
    )
    cash_out.status = "pending_approval"
    await db.flush()

    from courtpay_mcp.services.notifications import (
        cancel_settlements_for_transfers,
        notify_cash_out_terms_changed,
        reconcile_pair_settlement,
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
    await notify_cash_out_terms_changed(db, cash_out)

    # Recalculate balances for all affected members
    affected_ids = await _collect_affected_member_ids(db, cash_out, cash_out_uuid)
    await _recalculate_member_balances(db, affected_ids)

    await db.commit()
    return ok(
        "Expense reopened for editing",
        {
            "cash_out_id": str(cash_out.id),
            "status": "pending_approval",
        },
    )

async def _authorize_expense_update(
    db: AsyncSession,
    cash_out,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
) -> None:
    """RBAC guard: only the creator or an admin/owner may update an expense."""
    if not requester_member_id:
        return

    requester_member = await require_active_member(
        MemberRepo(db), tenant_uuid, requester_member_id
    )
    if cash_out.created_by == requester_member.id:
        return
    if not is_tenant_admin(requester_member, tenant_uuid):
        raise ValueError("Access denied: only the creator or admins/owners can update this expense.")

def _apply_expense_updates(
    cash_out,
    title: str | None,
    category: str | None,
    notes: str | None,
) -> list[str]:
    """Apply title/category/notes changes and return the applied field names."""
    updates = []
    if title is not None:
        cash_out.title = title
        updates.append("title")
    if category is not None:
        cash_out.category = category
        updates.append("category")
    if notes is not None:
        cash_out.notes = notes
        updates.append("notes")
    return updates

def _may_reopen_expense(cash_out, requester_uuid: uuid.UUID, is_admin: bool) -> bool:
    """Return True when the requester may reopen the expense."""
    is_creator = cash_out.created_by == requester_uuid
    is_payer = cash_out.paid_by == requester_uuid
    return is_creator or is_payer or is_admin

async def _authorize_expense_reopen(
    db: AsyncSession,
    cash_out,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
) -> None:
    """RBAC guard: creator, payer, or an admin/owner may reopen an expense."""
    if not requester_member_id:
        return

    requester_member = await require_active_member(
        MemberRepo(db), tenant_uuid, requester_member_id
    )
    is_admin = is_tenant_admin(requester_member, tenant_uuid)
    if not _may_reopen_expense(cash_out, requester_member.id, is_admin):
        raise ValueError("Access denied: only the creator, payer, or admins/owners can reopen expenses.")

async def _assert_no_completed_transfers(
    db: AsyncSession,
    cash_out_uuid: uuid.UUID,
) -> None:
    """Raise if any settlement transfer for the expense is already completed."""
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
            f"Cannot reopen: {len(completed_transfers)} settlement transfer(s) are already completed. "
            "Reject them first before reopening."
        )

async def _cancel_pending_transfers(
    db: AsyncSession,
    cash_out_uuid: uuid.UUID,
) -> None:
    """Cancel all pending settlement transfers to reverse outstanding debts."""
    from sqlalchemy import update as sa_update
    from courtpay_mcp.models.transfer import Transfer

    cancel_stmt = (
        sa_update(Transfer)
        .where(
            Transfer.cash_out_id == cash_out_uuid,
            Transfer.status == "pending",
        )
        .values(status="cancelled")
    )
    await db.execute(cancel_stmt)
