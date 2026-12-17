"""The expense tools: create, list, close, update and delete a shared expense.

The implementation is split by concern:

- ``_expense_validation`` — the field-level checks on an expense draft
- ``_expense_members`` — resolving the creator, the payer and the participants
- ``_expense_shares`` — the share arithmetic
- ``_expense_create`` — validating a draft and writing it
- ``_expense_detail`` — listing and reading expenses
- ``_expense_close`` — closing an expense and settling up
- ``_expense_cancel`` — cancelling and deleting
- ``_expense_update`` — changing the payer or the details, reopening

This module holds the tools themselves.
"""

from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.tools._response import ok, fail
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any
import uuid
from courtpay_mcp.tools._expense_create import validate_cash_out, create_expense, _authorize_expense_creation, create_multi_line_expense  # noqa: F401  (re-exported)
from courtpay_mcp.tools._expense_detail import list_expenses, _build_line_item_details, _aggregate_participant_totals, _build_shares_data, get_expense_detail  # noqa: F401  (re-exported)
from courtpay_mcp.tools._expense_close import _authorize_expense_close, _build_transfer_list, close_expense  # noqa: F401  (re-exported)
from courtpay_mcp.tools._expense_vote import cast_expense_vote  # noqa: F401  (re-exported)
from courtpay_mcp.tools._expense_cancel import _authorize_expense_cancel, _assert_no_completed_cancellation_transfers, cancel_expense, _authorize_expense_delete, _delete_expense_rows, delete_expense  # noqa: F401  (re-exported)
from courtpay_mcp.tools._expense_update import _load_expense_for_payer_update, _authorize_expense_payer_update, update_expense_payer, reopen_expense, _authorize_expense_update, _apply_expense_updates, _may_reopen_expense, _authorize_expense_reopen, _assert_no_completed_transfers, _cancel_pending_transfers  # noqa: F401  (re-exported)

# Re-exported so that callers can keep importing the share helpers from here.
from courtpay_mcp.tools._expense_shares import (  # noqa: F401
    _aggregate_shares,
    _apply_discount_to_share_maps,
    _expense_shares_list,
    calculate_shares,
)

async def update_expense(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    title: str | None = None,
    category: str | None = None,
    notes: str | None = None,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Update details of a pending expense.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        title: New title (optional)
        category: New category (optional)
        notes: New notes (optional)
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with updated expense data
    """
    repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: only the creator or admin/owner can update an expense
    await _authorize_expense_update(db, cash_out, tenant_uuid, requester_member_id)

    if cash_out.status not in ("pending_approval", "open"):
        raise ValueError(f"Cannot update expense with status: {cash_out.status}")

    updates = _apply_expense_updates(cash_out, title, category, notes)

    if not updates:
        return fail("No changes specified.")

    from courtpay_mcp.services.notifications import notify_cash_out_terms_changed

    await notify_cash_out_terms_changed(db, cash_out)
    await db.commit()
    return ok(
        "Expense updated",
        {
            "cash_out_id": str(cash_out.id),
            "title": cash_out.title,
            "category": cash_out.category,
            "notes": cash_out.notes,
        },
    )
