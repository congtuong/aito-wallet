"""MCP tools for the expense domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.expense_tools``.
"""

import re

from courtpay_mcp.money import line_subtotal, parse_quantity
from courtpay_mcp.server import current_db
from courtpay_mcp.tools._registration import mcp_tool
from courtpay_mcp.tenant_context import get_member_id, get_tenant_id
from courtpay_mcp.tools import expense_tools
from courtpay_mcp.tools._expense_validation import _normalize_marker_text
from courtpay_mcp.tools.domain_errors import failure_envelope

_TAX_ROW_PATTERN = re.compile(r"\b(vat|gtgt|tax|mwst|ust|iva)\b")


def _line_item_net_total(line_items: list[dict]) -> int:
    total = 0
    for item in line_items:
        quantity = parse_quantity(item.get("quantity", 1) or 1)
        total += line_subtotal(quantity, int(item["unit_price"])) - int(
            item.get("discount_amount", 0) or 0
        )
    return total


def _apply_invoice_discount(line_items: list[dict], discount_amount: int) -> list[dict]:
    """Spread a bill-wide discount over the lines that it reduces.

    The ledger keeps the discount per line, so the splits and the total stay
    consistent: the sum of the line amounts is exactly what was paid, and each
    line still records how much was taken off it.
    """
    nets = [
        line_subtotal(parse_quantity(item.get("quantity", 1) or 1), int(item["unit_price"]))
        - int(item.get("discount_amount", 0) or 0)
        for item in line_items
    ]
    net_total = sum(nets)
    if discount_amount <= 0:
        return line_items
    if discount_amount >= net_total:
        raise ValueError(
            f"discount_amount {discount_amount:,} VND must be smaller than the "
            f"line total {net_total:,} VND."
        )

    shares = [discount_amount * net // net_total for net in nets]
    remainder = discount_amount - sum(shares)
    if remainder:
        shares[nets.index(max(nets))] += remainder

    discounted: list[dict] = []
    for item, share in zip(line_items, shares, strict=True):
        updated = dict(item)
        updated["discount_amount"] = int(item.get("discount_amount", 0) or 0) + share
        discounted.append(updated)
    return discounted


def _assert_line_items_are_recordable(
    line_items: list[dict], total_amount: int, discount_amount: int
) -> None:
    """Check the itemised rows against the amount the user confirmed.

    The expense stores the paid total and every discount, and never VAT: a tax
    row is refused because the printed prices already contain it, and the rows
    (after the discounts) must reproduce the paid total exactly - a leftover
    difference means something is unexplained, which the user has to settle.
    """
    for item in line_items:
        description = _normalize_marker_text(str(item.get("description") or ""))
        if _TAX_ROW_PATTERN.search(description):
            raise ValueError(
                f"Line '{item.get('description')}' is a tax row. Do not record VAT: "
                "prices already include it and total_amount carries it. Remove the "
                "row and keep total_amount as the amount paid."
            )

    net_total = _line_item_net_total(line_items)
    if net_total != int(total_amount):
        raise ValueError(
            f"line_items minus discount_amount add up to {net_total:,} VND but "
            f"total_amount is {int(total_amount):,} VND. Fix the rows/total_amount; "
            "do not add a VAT row or invent a balancing row - ask the user which "
            "amount is right."
        )


@mcp_tool
@failure_envelope
async def create_expense(
    created_by_name: str,
    paid_by_name: str,
    title: str,
    category: str,
    total_amount: int,
    split_type: str,
    participant_names: list[str],
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
    line_items: list[dict] | None = None,
    discount_amount: int = 0,
) -> dict:
    """Create a shared expense with automatic split calculation.

    WORKFLOW: validate_cash_out → create_expense → close_expense
    Creates a PENDING expense. Balances do NOT change until a majority approves
    and close_expense runs.

    Args:
        created_by_name: Name/ID of the member creating the record.
        paid_by_name: Name/ID of the member who physically paid the bill.
        title: Short descriptive title (e.g., 'Badminton Court Booking').
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'.
        total_amount: Total amount in VND integer (e.g., 200000, NOT 200000.00).
        split_type: Strategy for dividing costs:
            - 'equal': Divides total equally among all participants (handles VND rounding).
            - 'custom': Each participant is assigned a specific VND amount. Requires custom_splits.
            - 'percentage': Each participant is assigned a percentage (must sum to 100). Requires custom_splits.
        participant_names: List of member names/IDs involved in the expense.
        custom_splits: Required when split_type is 'custom' or 'percentage'.
            For 'custom': {"Member A": 150000, "Member B": 50000} — amounts must sum to total_amount.
            For 'percentage': {"Member A": 75, "Member B": 25} — values must sum to 100.
        notes: Optional extra details about the expense.
        discount_amount: Discount printed on the receipt in VND (default 0).
            Without line_items it is stored on the CashOut row: total_amount
            stays the amount paid and the splits are allocated on it. With
            line_items it is spread over the lines instead, so each line
            records its own share and the splits still add up to the paid total.
        line_items: Optional itemised breakdown read from the source (receipt,
            invoice). Each item: description, unit_price, optional quantity /
            discount_amount. Copy the printed rows; do not invent rows to force
            the sum. Never add a VAT/tax row: prices include it and total_amount
            carries it (a tax row is refused). A discount printed for one item
            goes in that line's discount_amount; a discount for the whole bill
            goes in the discount_amount argument and is spread over the lines
            (each line records its share). total_amount is the amount actually
            paid, and the rows after discount must add up to it exactly.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, title, category, total_amount,
        status, paid_by_name, shares: [{member_id, name, amount}]}}.
        Use data.cash_out_id for subsequent calls (close_expense, etc.).

    Raises:
        ValueError: If participant not found, split math is invalid, or the line
            items do not sum to total_amount.
    """
    if line_items:
        discounted_items = _apply_invoice_discount(line_items, int(discount_amount or 0))
        _assert_line_items_are_recordable(
            discounted_items, total_amount, int(discount_amount or 0)
        )
        return await create_multi_line_expense(
            created_by_name,
            paid_by_name,
            discounted_items,
            split_type,
            participant_names,
            category,
            title,
            custom_splits,
            notes,
        )

    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.create_expense(
            db,
            tenant_id,
            created_by_name,
            paid_by_name,
            title,
            category,
            total_amount,
            split_type,
            participant_names,
            custom_splits,
            notes,
            requester_member_id=member_id,
            discount_amount=int(discount_amount or 0),
        )


@mcp_tool
async def create_cash_out(
    created_by_name: str,
    paid_by_name: str,
    title: str,
    category: str,
    total_amount: int,
    split_type: str,
    participant_names: list[str],
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> dict:
    """Alias for create_expense using cash-out terminology."""
    return await create_expense(
        created_by_name,
        paid_by_name,
        title,
        category,
        total_amount,
        split_type,
        participant_names,
        custom_splits,
        notes,
    )


@mcp_tool
@failure_envelope
async def create_multi_line_expense(
    created_by_name: str,
    paid_by_name: str,
    line_items: list[dict],
    split_type: str,
    participant_names: list[str],
    category: str = "other",
    title: str | None = None,
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> dict:
    """Create a complex expense with multiple different line items (invoice-style).

    WORKFLOW: validate_cash_out → create_multi_line_expense → close_expense
    Use when one payment covers multiple items where different groups share different items.
    Creates a PENDING expense. Balances do NOT change until a majority approves
    and close_expense runs.

    Args:
        created_by_name: Name/ID of the member creating the record.
        paid_by_name: Name/ID of the member who physically paid.
        line_items: List of dicts. Each dict:
            - 'description': (str, required) What this item is.
            - 'unit_price': (int, required) Price per unit in VND.
            - 'quantity': (number, optional) Default 1; up to 3 decimal places.
            - 'participant_names': (list[str], optional) Override default participants for this line.
            - 'split_type': (str, optional) Override default split type for this line.
            - 'custom_splits': (dict, optional) Override default splits for this line.
            - 'participant_slots': (dict, optional) Equal splits only. Share units per
              participant, e.g. {"Alice": 2, "Bob": 1} — Alice pays twice Bob's share.
              Omitted participants take 1 slot; each value is 1..1000 and the total
              is at most 1000. With every participant at 1 slot this is the plain
              equal split.
        split_type: Default split strategy ('equal', 'custom', 'percentage') for lines without override.
        participant_names: Default participants for lines without explicit participant_names.
        category: Overall category — 'booking', 'ministop', 'coaching', 'equipment', 'other' (default 'other').
        title: Optional title. Defaults to the first line item's description.
        custom_splits: Default split details for lines without explicit custom_splits.
        notes: Optional additional context.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, title, category, total_amount,
        status, paid_by_name, shares: [{member_id, name, amount}]}}.
        Use data.cash_out_id for subsequent calls (close_expense, etc.).

    Raises:
        ValueError: If participant not found, line items invalid, or split math is invalid.

    Example:
        line_items=[
            {"description": "Court fee", "unit_price": 200000, "quantity": 1},
            {"description": "Shuttlecocks", "unit_price": 50000, "quantity": 2, "participant_names": ["Alice", "Bob"]}
        ]
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.create_multi_line_expense(
            db,
            tenant_id,
            created_by_name,
            paid_by_name,
            line_items,
            split_type,
            participant_names,
            category,
            custom_splits,
            notes,
            title,
            requester_member_id=member_id,
        )


@mcp_tool
async def create_multi_line_cash_out(
    created_by_name: str,
    paid_by_name: str,
    line_items: list[dict],
    split_type: str,
    participant_names: list[str],
    category: str = "other",
    title: str | None = None,
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> dict:
    """Alias for create_multi_line_expense using cash-out terminology."""
    return await create_multi_line_expense(
        created_by_name,
        paid_by_name,
        line_items,
        split_type,
        participant_names,
        category,
        title,
        custom_splits,
        notes,
    )


@mcp_tool
async def validate_cash_out(
    created_by_name: str,
    paid_by_name: str,
    category: str,
    split_type: str = "equal",
    participant_names: list[str] | None = None,
    title: str | None = None,
    total_amount: int | None = None,
    line_items: list[dict] | None = None,
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> dict:
    """Dry-run validation of an expense before creation. ALWAYS call this for complex expenses.

    Validates participant names exist, split math is correct, and shows what the final
    amounts would be — without writing anything to the database.

    WORKFLOW: validate_cash_out → (if ok) create_expense or create_multi_line_expense

    Args:
        created_by_name: Name/ID of the member creating the record.
        paid_by_name: Name/ID of the member who paid.
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'.
        split_type: 'equal' (default), 'custom', or 'percentage'.
        participant_names: List of member names/IDs to split among.
        title: Optional expense title.
        total_amount: Total amount in VND for single-line expenses.
        line_items: List of line item dicts for multi-line expenses (same format as create_multi_line_expense).
        custom_splits: Required for 'custom'/'percentage' splits. See create_expense for format.
        notes: Optional notes.

    Returns:
        Dict with keys:
        - 'ok': bool — true if validation passes.
        - 'errors': list[str] — validation errors (empty if ok).
        - 'missing_members': list[str] — names not found in the group.
        - 'computed_total': int — the calculated total from line items or total_amount.
        - 'warnings': list[str] — total_amount the line items did not confirm, an
          adopted final payable, or a withheld-shares mismatch; ask the user before
          creating and resolve the mismatch before asking to confirm when shares are withheld.
        - 'shares': list[{name, amount}] — final amount each participant pays,
          computed by the same split/discount/rounding helpers as the write path;
          empty when validation fails or line_items total does not match computed_total.
        - 'line_item_shares': list[{description, quantity, unit_price, discount_amount,
          amount, shares: list[{name, amount}]}] — per-line share detail for multi-line
          drafts; empty for single-line drafts, failed validation, or a total mismatch.
        - 'normalized_draft': dict — the data ready to pass to create_expense/create_multi_line_expense.

    Next steps:
        - If ok=true and no missing_members and shares is non-empty → show the preview using
          'shares' / 'line_item_shares' (never recompute splits in prose), ask for confirmation,
          then call create_expense or create_multi_line_expense after the user confirms.
        - If line_items total does not match computed_total (shares withheld): do not ask for
          confirmation with mismatched numbers. Re-validate corrected line items that add up to
          the payable total, or validate the net-only draft (total_amount + participants,
          without line_items), then preview the resulting shares and total.
        - If missing_members is non-empty → use add_member first, then re-validate.
        - If errors is non-empty → show errors to user and ask for corrections.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await expense_tools.validate_cash_out(
            db,
            tenant_id,
            created_by_name=created_by_name,
            paid_by_name=paid_by_name,
            category=category,
            split_type=split_type,
            participant_names=participant_names,
            title=title,
            total_amount=total_amount,
            line_items=line_items,
            custom_splits=custom_splits,
            notes=notes,
        )


@mcp_tool
async def list_expenses(
    status: str | None = None,
    category: str | None = None,
    title_search: str | None = None,
    paid_by_name: str | None = None,
) -> dict:
    """List expenses (cash-outs) for the current tenant with optional filters.

    Args:
        status: Filter by status ('pending_approval', 'closed', 'cancelled').
        category: Filter by category (e.g., 'booking', 'shuttlecock').
        title_search: Case-insensitive partial match on expense title.
        paid_by_name: Filter by the member who paid (name or ID).

    Returns:
        Structured response with expense list, newest first. Every row carries
        ``created_at`` (ISO), so "the latest expense" is the first row, not a
        guess from the titles.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await expense_tools.list_expenses(
            db, tenant_id, status, category, title_search, paid_by_name
        )


@mcp_tool
@failure_envelope
async def close_expense(cash_out_id: str) -> dict:
    """Finalize a PENDING expense — creates settlement transfers and updates balances.

    STATE: pending_approval → closed. This is the CRITICAL step that makes
    balances change. The expense needs a strict majority of participant
    approvals; an admin/owner may override. The final approve_expense vote
    closes it automatically, so call this only to force an admin close.

    Side effects:
    - Sets expense status to 'closed'.
    - Creates PENDING transfer from each participant to the payer.
    - Recalculates balances for all affected members.

    Args:
        cash_out_id: The UUID of the PENDING expense (from create_expense return value).

    Returns:
        Structured dict: {success, message, data: {cash_out_id, status, transfers:
        [{id, from_name, to_name, amount}]}}.

    After closing: Guide users to debt-settlement skill to settle the pending transfers
    via QR code (generate_bank_transfer_qr) or request_payment_review/approve_payment_review.

    Raises:
        ValueError: If expense not found, access denied, or the approval threshold
            is not met (non-admin).
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.close_expense(
            db, cash_out_id, tenant_id, requester_member_id=member_id
        )


@mcp_tool
@failure_envelope
async def approve_expense(cash_out_id: str) -> dict:
    """Approve a PENDING shared expense as one of its participants.

    A strict majority of the members with a non-zero share must approve before
    the expense closes. The final approval creates the settlement transfers.

    Args:
        cash_out_id: The UUID of the pending expense.

    Returns:
        Structured dict with the status and the approval tally.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.cast_expense_vote(
            db, tenant_id, cash_out_id, member_id, "approve"
        )


@mcp_tool
@failure_envelope
async def reject_expense(cash_out_id: str) -> dict:
    """Reject a PENDING shared expense as one of its participants.

    A strict majority of rejections cancels the expense; no settlements are
    created.

    Args:
        cash_out_id: The UUID of the pending expense.

    Returns:
        Structured dict with the status and the approval tally.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.cast_expense_vote(
            db, tenant_id, cash_out_id, member_id, "reject"
        )


@mcp_tool
@failure_envelope
async def update_expense_payer(cash_out_id: str, new_paid_by_name: str) -> dict:
    """Change the member who paid for a pending expense.

    Args:
        cash_out_id: The expense/cash out UUID
        new_paid_by_name: Name or ID of the newly assigned payer

    Returns:
        Structured dict: {success, message, data: {cash_out_id, new_paid_by_name}}.

    Raises:
        ValueError: If new payer not found or the expense is not pending.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.update_expense_payer(
            db, tenant_id, cash_out_id, new_paid_by_name, requester_member_id=member_id
        )


@mcp_tool
async def get_expense_detail(cash_out_id: str) -> dict:
    """Get detailed information about a specific expense, including its status.

    Shows title, category, total amount, current status
        (pending_approval/closed/cancelled), approval tally,
    all line items, and each participant's share breakdown.
    Use this before calling update_expense, close_expense, or cancel_expense
    to verify the current status and determine allowed actions.

    Args:
        cash_out_id: The UUID of the expense.

    Returns:
        Structured dict: {success, message, data: {id, title, category, total_amount, status,
        paid_by_name, created_by_name, notes, line_items, shares: [{member_id, name, amount}]}}.
        Check data.status to determine next action: 'pending_approval' → approve/reject/update/delete,
        'closed' → cancel, 'cancelled' → final state.

    Raises:
        ValueError: If expense not found or access denied.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await expense_tools.get_expense_detail(db, tenant_id, cash_out_id)


@mcp_tool
@failure_envelope
async def update_expense(
    cash_out_id: str,
    title: str | None = None,
    category: str | None = None,
    notes: str | None = None,
) -> dict:
    """Update title, category, or notes of a PENDING expense.

    STATE: Only works on 'pending_approval' expenses. Closed/cancelled expenses cannot be updated.
    At least one optional field must be provided.

    Args:
        cash_out_id: The UUID of the expense to update.
        title: New title (optional).
        category: New category — 'booking', 'ministop', 'coaching', 'equipment', 'other' (optional).
        notes: New notes (optional).

    Returns:
        Structured dict: {success, message, data: {cash_out_id, title, category, notes}}.
        Returns fail envelope if no changes specified.

    Raises:
        ValueError: If expense not found or not pending.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.update_expense(
            db,
            tenant_id,
            cash_out_id,
            title,
            category,
            notes,
            requester_member_id=member_id,
        )


@mcp_tool
@failure_envelope
async def cancel_expense(cash_out_id: str) -> dict:
    """Cancel a CLOSED expense and reverse all its settlement transfers.

    STATE: closed → cancelled. Only works on closed expenses (not pending, not already cancelled).
    DESTRUCTIVE: Always confirm with user before calling.

    What happens:
    - All PENDING settlement transfers from this expense are cancelled.
    - Member balances are recalculated (reversed).
    - Cannot cancel if any settlement transfer is already completed (ask user to handle that first).

    Args:
        cash_out_id: The UUID of the CLOSED expense to cancel.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, status}}.

    Raises:
        ValueError: If expense not found, not 'closed', or has completed transfers.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.cancel_expense(
            db, tenant_id, cash_out_id, requester_member_id=member_id
        )


@mcp_tool
async def reopen_expense(cash_out_id: str) -> dict:
    """Reopen a CLOSED or CANCELLED expense back to PENDING for editing.

    STATE: closed/cancelled → open. Reverses all balance changes from closure.
    DESTRUCTIVE: Always confirm with user before calling.

    What happens:
    - All PENDING settlement transfers from this expense are cancelled.
    - Member balances are recalculated (reversing the split balance logic).
    - Status transitions back to 'pending_approval' so it can be edited and re-approved.
    - Cannot reopen if any settlement transfer is already completed.

    Args:
        cash_out_id: The UUID of the CLOSED or CANCELLED expense to reopen.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, status}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.reopen_expense(
            db, tenant_id, cash_out_id, requester_member_id=member_id
        )


@mcp_tool
@failure_envelope
async def delete_expense(cash_out_id: str) -> dict:
    """Delete a PENDING expense permanently. For closed expenses, use cancel_expense instead.

    STATE: pending_approval → deleted. Only works on unfinalized expenses.
    DESTRUCTIVE: Always confirm with user before calling.

    Args:
        cash_out_id: The UUID of the PENDING expense to delete.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, deleted}}.

    Raises:
        ValueError: If expense not found or not pending.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await expense_tools.delete_expense(
            db, tenant_id, cash_out_id, requester_member_id=member_id
        )
