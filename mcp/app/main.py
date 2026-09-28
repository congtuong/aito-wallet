"""MCP server with code-enforced tenant isolation.

All tools receive tenant_id from middleware-injected context, NOT as parameters.
This makes it impossible for an LLM agent to access another tenant's data,
even through prompt injection.
"""
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.config import settings
from app.database import async_session
from app.middleware import ApiKeyMiddleware
from app.tenant_context import get_tenant_id, get_member_id
from app.tools import (
    member_tools,
    expense_tools,
    transfer_tools,
    report_tools,
    payment_tools,
    recurring_tools,
    notification_tools,
    activity_tools,
    note_tools,
    settlement_tools,
    event_tools,
)


# Create MCP server (v2 API; FastMCP was renamed to MCPServer in mcp 2.x)
mcp = MCPServer("badminton-tools")


@asynccontextmanager
async def get_db():
    """Get database session for MCP tools."""
    async with async_session() as session:
        yield session


# ===== MEMBER TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def list_members(search: str | None = None) -> dict:
    """List all members with their current balances.

    Retrieves a list of all members (real and ghost) associated with the current tenant,
    showing their unique ID, name, and current financial balance.

    Args:
        search: Optional name filter (case-insensitive partial match).

    Returns:
        Structured response with member list.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await member_tools.list_members(db, tenant_id, search)


@mcp.tool()
async def get_balance(name: str) -> dict:
    """Get the current balance for a specific member by name or ID.

    Args:
        name: The member's name or their UUID string.

    Returns:
        Structured dict: {success, message, data: {id, name, balance}}.
        Positive balance = owed money; negative = owes money.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await member_tools.get_balance(db, tenant_id, name)


@mcp.tool()
async def add_member(name: str, phone: str | None = None) -> dict:
    """Add a new 'ghost member' to the group.

    A ghost member is a person tracked for balance purposes who doesn't have an individual
    account/login for the system. Useful for tracking irregular participants.

    Args:
        name: The display name of the new member.
        phone: The phone number of the member (optional). Used for auto-linking to real accounts.

    Returns:
        Structured dict: {success, message, data: {id, name, balance, role}}.
        Returns fail envelope if name already exists.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await member_tools.add_member(db, tenant_id, name, phone, requester_member_id=member_id)


@mcp.tool()
async def update_member(
    member_identifier: str,
    name: str | None = None,
    role: str | None = None,
    phone: str | None = None,
) -> dict:
    """Update a member's name, role, or phone.

    Args:
        member_identifier: The member's current name or UUID.
        name: New display name (optional). Must be unique within the group.
        role: New role — one of 'owner', 'admin', 'member', 'guest' (optional).
        phone: New phone number (optional).

    Returns:
        Structured dict: {success, message, data: {id, name, role}}.
        Returns fail envelope if no changes specified.

    Raises:
        ValueError: If new name conflicts with existing member or member not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await member_tools.update_member(db, tenant_id, member_identifier, name, role, phone, requester_member_id=member_id)


@mcp.tool()
async def remove_member(member_identifier: str) -> dict:
    """Remove a member from the group.

    DESTRUCTIVE: Always confirm with user before calling.
    Restrictions:
    - Cannot remove the owner (must transfer ownership first).
    - Cannot remove members with pending settlement transfers.

    Args:
        member_identifier: The member's name or UUID.

    Returns:
        Structured dict: {success, message, data: {id, name, removed}}.

    Raises:
        ValueError: If member is the owner or has pending transfers.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await member_tools.remove_member(db, tenant_id, member_identifier, requester_member_id=member_id)


# ===== EXPENSE TOOLS (NO tenant_id parameter) =====


@mcp.tool()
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
) -> dict:
    """Create a shared expense with automatic split calculation.

    WORKFLOW: validate_cash_out → create_expense → close_expense
    Creates an OPEN expense. Balances do NOT change until close_expense is called.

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

    Returns:
        Structured dict: {success, message, data: {cash_out_id, title, category, total_amount,
        status, paid_by_name, shares: [{member_id, name, amount}]}}.
        Use data.cash_out_id for subsequent calls (close_expense, etc.).

    Raises:
        ValueError: If participant not found or split math is invalid.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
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
        )


@mcp.tool()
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
    Creates an OPEN expense. Balances do NOT change until close_expense is called.

    Args:
        created_by_name: Name/ID of the member creating the record.
        paid_by_name: Name/ID of the member who physically paid.
        line_items: List of dicts. Each dict:
            - 'description': (str, required) What this item is.
            - 'unit_price': (int, required) Price per unit in VND.
            - 'quantity': (int, optional) Default 1.
            - 'participant_names': (list[str], optional) Override default participants for this line.
            - 'split_type': (str, optional) Override default split type for this line.
            - 'custom_splits': (dict, optional) Override default splits for this line.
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
    async with get_db() as db:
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


@mcp.tool()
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


@mcp.tool()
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
        - 'normalized_draft': dict — the data ready to pass to create_expense/create_multi_line_expense.

    Next steps:
        - If ok=true and no missing_members → proceed to create_expense or create_multi_line_expense.
        - If missing_members is non-empty → use add_member first, then re-validate.
        - If errors is non-empty → show errors to user and ask for corrections.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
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


@mcp.tool()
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


@mcp.tool()
async def list_expenses(
    status: str | None = None,
    category: str | None = None,
    title_search: str | None = None,
    paid_by_name: str | None = None,
) -> dict:
    """List expenses (cash-outs) for the current tenant with optional filters.

    Args:
        status: Filter by status ('open', 'closed', 'cancelled').
        category: Filter by category (e.g., 'booking', 'shuttlecock').
        title_search: Case-insensitive partial match on expense title.
        paid_by_name: Filter by the member who paid (name or ID).

    Returns:
        Structured response with expense list.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await expense_tools.list_expenses(db, tenant_id, status, category, title_search, paid_by_name)


@mcp.tool()
async def close_expense(cash_out_id: str) -> dict:
    """Finalize an OPEN expense — creates settlement transfers and updates member balances.

    STATE: open → closed. This is the CRITICAL step that makes balances change.
    Before calling: expense must be in 'open' status (check via get_expense_detail).

    Side effects:
    - Sets expense status to 'closed'.
    - Creates PENDING transfer from each participant to the payer.
    - Recalculates balances for all affected members.

    Args:
        cash_out_id: The UUID of the OPEN expense (from create_expense return value).

    Returns:
        Structured dict: {success, message, data: {cash_out_id, status, transfers:
        [{id, from_name, to_name, amount}]}}.

    After closing: Guide users to debt-settlement skill to settle the pending transfers
    via QR code (generate_bank_transfer_qr) or request_payment_review/approve_payment_review.

    Raises:
        ValueError: If expense not found, access denied, or not in 'open' status.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await expense_tools.close_expense(db, cash_out_id, tenant_id, requester_member_id=member_id)


@mcp.tool()
async def update_expense_payer(cash_out_id: str, new_paid_by_name: str) -> dict:
    """Change the member who paid for an open expense.

    Args:
        cash_out_id: The expense/cash out UUID
        new_paid_by_name: Name or ID of the newly assigned payer

    Returns:
        Structured dict: {success, message, data: {cash_out_id, new_paid_by_name}}.

    Raises:
        ValueError: If new payer not found or expense not open.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await expense_tools.update_expense_payer(db, tenant_id, cash_out_id, new_paid_by_name, requester_member_id=member_id)


@mcp.tool()
async def get_expense_detail(cash_out_id: str) -> dict:
    """Get detailed information about a specific expense, including its status.

    Shows title, category, total amount, current status (open/closed/cancelled),
    all line items, and each participant's share breakdown.
    Use this before calling update_expense, close_expense, or cancel_expense
    to verify the current status and determine allowed actions.

    Args:
        cash_out_id: The UUID of the expense.

    Returns:
        Structured dict: {success, message, data: {id, title, category, total_amount, status,
        paid_by_name, created_by_name, notes, line_items, shares: [{member_id, name, amount}]}}.
        Check data.status to determine next action: 'open' → update/close/delete,
        'closed' → cancel, 'cancelled' → final state.

    Raises:
        ValueError: If expense not found or access denied.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await expense_tools.get_expense_detail(db, tenant_id, cash_out_id)


@mcp.tool()
async def update_expense(
    cash_out_id: str,
    title: str | None = None,
    category: str | None = None,
    notes: str | None = None,
) -> dict:
    """Update title, category, or notes of an OPEN expense.

    STATE: Only works on 'open' expenses. Closed/cancelled expenses cannot be updated.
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
        ValueError: If expense not found or not in 'open' status.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await expense_tools.update_expense(db, tenant_id, cash_out_id, title, category, notes, requester_member_id=member_id)


@mcp.tool()
async def cancel_expense(cash_out_id: str) -> dict:
    """Cancel a CLOSED expense and reverse all its settlement transfers.

    STATE: closed → cancelled. Only works on closed expenses (not open, not already cancelled).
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
    async with get_db() as db:
        return await expense_tools.cancel_expense(db, tenant_id, cash_out_id, requester_member_id=member_id)


@mcp.tool()
async def reopen_expense(cash_out_id: str) -> dict:
    """Reopen a CLOSED or CANCELLED expense back to OPEN status for editing.

    STATE: closed/cancelled → open. Reverses all balance changes from closure.
    DESTRUCTIVE: Always confirm with user before calling.

    What happens:
    - All PENDING settlement transfers from this expense are cancelled.
    - Member balances are recalculated (reversing the split balance logic).
    - Status transitions back to 'open' so it can be edited/updated.
    - Cannot reopen if any settlement transfer is already completed.

    Args:
        cash_out_id: The UUID of the CLOSED or CANCELLED expense to reopen.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, status}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await expense_tools.reopen_expense(db, tenant_id, cash_out_id, requester_member_id=member_id)


@mcp.tool()
async def delete_expense(cash_out_id: str) -> dict:
    """Delete an OPEN expense permanently. For closed expenses, use cancel_expense instead.

    STATE: open → deleted. Only works on open (unfinalized) expenses.
    DESTRUCTIVE: Always confirm with user before calling.

    Args:
        cash_out_id: The UUID of the OPEN expense to delete.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, deleted}}.

    Raises:
        ValueError: If expense not found or not in 'open' status.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await expense_tools.delete_expense(db, tenant_id, cash_out_id, requester_member_id=member_id)


# ===== TRANSFER TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def create_transfer(
    from_name: str,
    to_name: str,
    amount: int,
    description: str | None = None,
    created_by_name: str | None = None,
) -> dict:
    """Create a money transfer between members (records as completed immediately).

    This directly records a completed money transfer between two members (real or ghost),
    updating their balances immediately.

    Args:
        from_name: Sender's name or UUID.
        to_name: Receiver's name or UUID.
        amount: Transfer amount in VND.
        description: Optional transfer description.
        created_by_name: Optional name or UUID of the member creating the record (defaults to sender).

    Returns:
        Structured response indicating success and transfer details.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await transfer_tools.create_transfer(
            db=db,
            tenant_id=tenant_id,
            from_id=from_name,
            to_id=to_name,
            amount=amount,
            description=description,
            created_by_id=created_by_name,
            requester_member_id=member_id,
        )


@mcp.tool()
async def update_transfer(
    transfer_id: str,
    amount: int | None = None,
    description: str | None = None,
    status: str | None = None,
) -> dict:
    """Update a manual transfer's amount, description, or status.

    Args:
        transfer_id: UUID of the transfer to update.
        amount: New amount in VND (optional).
        description: New transfer description (optional).
        status: New status - one of 'pending', 'progressing', 'completed', 'rejected', 'cancelled' (optional).

    Returns:
        Structured response with updated transfer details.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await transfer_tools.update_transfer(
            db=db,
            tenant_id=tenant_id,
            transfer_id=transfer_id,
            amount=amount,
            description=description,
            status=status,
            requester_member_id=member_id,
        )


@mcp.tool()
async def list_transfers(
    status: str | None = None,
    from_name: str | None = None,
    to_name: str | None = None,
) -> dict:
    """List financial transfers for the current tenant with optional filters.

    Args:
        status: Filter by status ('pending', 'completed', 'progressing').
        from_name: Filter by sender name/ID.
        to_name: Filter by receiver name/ID.

    Returns:
        Structured response with transfer list.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await transfer_tools.list_transfers(db, tenant_id, status, from_name, to_name)


@mcp.tool()
async def delete_transfer(transfer_id: str) -> dict:
    """Delete a transfer and recalculate affected member balances.

    DESTRUCTIVE: Reverses the financial impact. Always confirm with user before calling.
    Use ONLY when the user explicitly asks to reverse a completed transfer.

    Args:
        transfer_id: The UUID of the transfer to delete.

    Returns:
        Structured dict: {success, message, data: {transfer_id, deleted}}.

    Raises:
        ValueError: If transfer not found or access denied.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await transfer_tools.delete_transfer(db, tenant_id, transfer_id, requester_member_id=member_id)


@mcp.tool()
async def get_debt_summary() -> dict:
    """Get an aggregated debt summary for the group.

    Shows counts and totals for pending and in-progress settlement transfers.
    Use before generate_bank_transfer_qr to show users what's owed.

    Returns:
        Structured dict: {success, message, data: {pending: {count, total},
        progressing: {count, total}, total_owed}}.

    Also see: get_debts() for simplified who-owes-whom relationships.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await transfer_tools.get_debt_summary(db, tenant_id)


# ===== REPORT TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def get_summary() -> dict:
    """Get a high-level summary of group finances for the current tenant.

    Returns:
        Structured dict: {success, message, data: {total_topups, total_cash_outs,
        total_transfers, categories: [{category, total_amount, count}]}}.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await report_tools.get_summary(db, tenant_id)


@mcp.tool()
async def get_debts() -> dict:
    """Get a report of simplified debt relationships.

    Uses a simplification algorithm to minimize the number of actual payments needed
    to clear all debts within the group.

    Returns:
        Structured dict: {success, message, data: {debts: [{from_name, to_name, amount,
        from_member_id, to_member_id}]}}.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await report_tools.get_debts(db, tenant_id)


@mcp.tool()
async def get_monthly_report() -> dict:
    """Get a monthly chronological breakdown of all group financial activity.

    Returns:
        Structured dict: {success, message, data: {months: [{month, topups, cash_outs,
        transfers}]}}.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await report_tools.get_monthly_report(db, tenant_id)


# ===== PAYMENT TOOLS (DIRECT DB) =====


@mcp.tool()
async def generate_bank_transfer_qr(transfer_id: str) -> dict:
    """Generate a VietQR code for a PENDING transfer so the payer can scan and pay.

    WORKFLOW: list_transfers → generate_bank_transfer_qr → (payer pays) → request_payment_review → approve_payment_review
    Bank account is resolved automatically: tenant default config → receiver's personal bank info.

    Args:
        transfer_id: UUID of the PENDING transfer (from close_expense or list_transfers).

    Returns:
        Structured dict: {success, message, data: {transfer_id, amount, description,
        transfer_content, status, bank_bin, bank_account_number, bank_account_name, qr_payload}}.
        The qr_payload is a VietQR image URL rendered by the frontend.

    After generating: Payer pays via bank app, then call request_payment_review to signal payment sent.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await payment_tools.generate_bank_transfer_qr(db, tenant_id, transfer_id)


@mcp.tool()
async def request_payment_review(payment_id: str) -> dict:
    """Payer confirms they sent the money. Transfer status: pending → progressing.

    WORKFLOW STEP: Called after payer has transferred money via bank (following generate_bank_transfer_qr).
    Notifies the receiver that payment is ready for review.

    Args:
        payment_id: UUID of the transfer record (same as transfer_id).

    Returns:
        Dict with updated payment status ('progressing').

    Next step: Receiver calls approve_payment_review or reject_payment_review.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await payment_tools.request_payment_review(db, tenant_id, payment_id, requester_member_id=member_id)


@mcp.tool()
async def approve_payment_review(payment_id: str) -> dict:
    """Receiver confirms money was received. Transfer status: progressing → completed.

    WORKFLOW STEP: Called by the receiver after verifying the payment in their bank account.
    Finalizes the transfer and updates both members' balances.

    Args:
        payment_id: UUID of the transfer record (same as transfer_id).

    Returns:
        Dict with updated status ('completed'). Balances are recalculated.

    After approval: Optionally call get_balance to show updated balances to both parties.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await payment_tools.approve_payment_review(db, tenant_id, payment_id, requester_member_id=member_id)


@mcp.tool()
async def reject_payment_review(payment_id: str) -> dict:
    """Receiver rejects payment — money was NOT received or amount is wrong.

    WORKFLOW STEP: Called by the receiver when the payment doesn't match.
    Transfer status: progressing → rejected. Payer can re-attempt.

    Args:
        payment_id: UUID of the transfer record (same as transfer_id).

    Returns:
        Dict with updated status ('rejected').

    After rejection: Suggest using add_note to discuss the issue on the related expense.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await payment_tools.reject_payment_review(db, tenant_id, payment_id, requester_member_id=member_id)


# ===== RECURRING EXPENSE TOOLS =====


@mcp.tool()
async def list_recurring(
    is_active: bool | None = None,
    category: str | None = None,
    title_search: str | None = None,
) -> dict:
    """List recurring expense templates for the group.

    Args:
        is_active: Filter by active status - true for active, false for paused.
        category: Filter by category.
        title_search: Case-insensitive partial match on template title.

    Returns:
        Structured response with recurring template list.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await recurring_tools.list_recurring(db, tenant_id, is_active, category, title_search)


@mcp.tool()
async def create_recurring(
    created_by_name: str,
    paid_by_name: str,
    title: str,
    category: str,
    total_amount: int,
    cron_pattern: str,
    line_items: list[dict] | None = None,
    split_type: str = "equal",
    participant_names: list[str] | None = None,
    discount_amount: int = 0,
) -> dict:
    """Create a recurring expense template that can be executed periodically.

    WORKFLOW: create_recurring → (on schedule) execute_recurring → close_expense
    Templates do NOT affect balances. Only execute_recurring + close_expense does.

    Args:
        created_by_name: Name/ID of the member creating the template.
        paid_by_name: Name/ID of the member who usually pays.
        title: Template title (e.g., 'Weekly Court Booking').
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'.
        total_amount: Amount in VND integer.
        cron_pattern: Recurrence pattern:
            - 'weekly:mon' through 'weekly:sun' — weekly on specific weekday.
            - 'monthly:1' through 'monthly:31' — monthly on specific day.
        line_items: Optional list of line item dicts (same format as create_multi_line_expense).
        split_type: Default split strategy — 'equal', 'custom', or 'percentage'.
        participant_names: Default participant names/IDs for each execution.

    Returns:
        Structured dict: {success, message, data: {id, title, category, total_amount,
        paid_by_name, cron_pattern, is_active}}.

    Note: Template is created in 'active' state. Use toggle_recurring to pause.

    Raises:
        ValueError: If creator or payer not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await recurring_tools.create_recurring(
            db, tenant_id, created_by_name, paid_by_name,
            title, category, total_amount, cron_pattern,
            line_items, split_type, participant_names, discount_amount,
            requester_member_id=member_id,
        )


@mcp.tool()
async def update_recurring(
    recurring_id: str,
    title: str | None = None,
    category: str | None = None,
    total_amount: int | None = None,
    cron_pattern: str | None = None,
) -> dict:
    """Update a recurring expense template.

    Args:
        recurring_id: The UUID of the recurring template.
        title: New title (optional).
        category: New category (optional).
        total_amount: New amount in VND (optional).
        cron_pattern: New schedule pattern (optional).

    Returns:
        Structured dict: {success, message, data: {id, title, category, total_amount,
        cron_pattern}}. Returns fail envelope if no changes specified.

    Raises:
        ValueError: If recurring template not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await recurring_tools.update_recurring(
            db, tenant_id, recurring_id, title, category, total_amount, cron_pattern,
            requester_member_id=member_id,
        )


@mcp.tool()
async def toggle_recurring(recurring_id: str) -> dict:
    """Toggle a recurring expense between active and paused.

    Args:
        recurring_id: The UUID of the recurring template.

    Returns:
        Structured dict: {success, message, data: {id, title, is_active}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await recurring_tools.toggle_recurring(db, tenant_id, recurring_id, requester_member_id=member_id)


@mcp.tool()
async def delete_recurring(recurring_id: str) -> dict:
    """Delete a recurring expense template.

    Args:
        recurring_id: The UUID of the recurring template.

    Returns:
        Structured dict: {success, message, data: {id, title, deleted}}.

    Raises:
        ValueError: If recurring template not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await recurring_tools.delete_recurring(db, tenant_id, recurring_id, requester_member_id=member_id)


@mcp.tool()
async def execute_recurring(recurring_id: str) -> dict:
    """Execute a recurring template to create a new OPEN expense.

    WORKFLOW: execute_recurring → close_expense (to update balances)
    Creates an OPEN expense using the template's stored participants, amounts, and splits.
    The expense does NOT affect balances until close_expense is called.

    Args:
        recurring_id: UUID of the ACTIVE recurring template.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, title, category, total_amount,
        paid_by_name, status, source_recurring_id}}. Use data.cash_out_id for close_expense.

    Raises:
        ValueError: If template not found, paused, or payer no longer exists.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await recurring_tools.execute_recurring(db, tenant_id, recurring_id, requester_member_id=member_id)


# ===== NOTIFICATION TOOLS =====


@mcp.tool()
async def list_notifications(
    unread_only: bool = False,
    type: str | None = None,
) -> dict:
    """List notifications for the current authenticated member.

    Args:
        unread_only: Set to true to show only unread notifications.
        type: Filter by notification type (e.g., 'payment', 'reminder').

    Returns:
        Structured response with notification list.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await notification_tools.list_notifications(
            db, tenant_id, member_id, unread_only, type,
        )


@mcp.tool()
async def mark_notification_read(
    notification_id: str,
) -> dict:
    """Mark a notification as read for the authenticated member.

    Args:
        notification_id: The UUID of the notification.

    Returns:
        Structured dict: {success, message, data: {notification_id, is_read}}.

    Raises:
        ValueError: If notification not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await notification_tools.mark_notification_read(
            db, tenant_id, member_id, notification_id,
        )


@mcp.tool()
async def mark_all_notifications_read() -> dict:
    """Mark all notifications as read for the authenticated member.

    Returns:
        Structured dict: {success, message, data: {count}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await notification_tools.mark_all_notifications_read(
            db, tenant_id, member_id,
        )


# ===== ACTIVITY LOG TOOLS =====


@mcp.tool()
async def get_activity_log(
    member_identifier: str | None = None,
    limit: int = 20,
    action: str | None = None,
    entity_type: str | None = None,
) -> dict:
    """Get recent activity log for the group.

    Args:
        member_identifier: Filter by member name/ID (optional).
        limit: Maximum number of entries to return (default 20, max 100).
        action: Filter by action type (e.g., 'created', 'closed', 'deleted').
        entity_type: Filter by entity type (e.g., 'cash_out', 'transfer', 'member').

    Returns:
        Structured response with activity log entries.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await activity_tools.get_activity_log(
            db, tenant_id, member_identifier, min(limit, 100), action, entity_type,
        )


# ===== NOTE TOOLS =====


@mcp.tool()
async def list_notes(cash_out_id: str) -> dict:
    """List notes/comments on an expense.

    Args:
        cash_out_id: The UUID of the expense.

    Returns:
        Structured dict: {success, message, data: {notes: [{id, author_name, content,
        created_at}]}}.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await note_tools.list_notes(db, tenant_id, cash_out_id)


@mcp.tool()
async def add_note(
    cash_out_id: str,
    author_name: str,
    content: str,
) -> dict:
    """Add a note/comment to an expense for discussion.

    Args:
        cash_out_id: The UUID of the expense.
        author_name: Name/ID of the member adding the note.
        content: The note content.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, author_name}}.

    Raises:
        ValueError: If expense or author not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await note_tools.add_note(db, tenant_id, cash_out_id, author_name, content, requester_member_id=member_id)


@mcp.tool()
async def delete_note(note_id: str) -> dict:
    """Delete a note from an expense.

    Args:
        note_id: The UUID of the note to delete.

    Returns:
        Structured dict: {success, message, data: {note_id, deleted}}.

    Raises:
        ValueError: If note not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await note_tools.delete_note(db, tenant_id, note_id, requester_member_id=member_id)


# ===== SETTLEMENT TOOLS =====


@mcp.tool()
async def get_debt_pairs() -> dict:
    """Get aggregated debts grouped by creditor for the current member.

    Shows who the current member owes money to, with total amounts and transfer counts.
    Use before settle_all_debts to show users their debt overview.

    Returns:
        Structured dict: {success, message, data: {debt_pairs: [{to_member_id,
        to_member_name, total_amount, transfer_count}]}}.

    Also see: get_debt_summary() for group-wide debt overview.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await settlement_tools.get_debt_pairs(db, tenant_id)


@mcp.tool()
async def settle_all_debts(
    to_member_identifier: str,
    bank_config_id: str | None = None,
) -> dict:
    """Settle ALL debts to one creditor in a single batch payment with a VietQR code.

    WORKFLOW: get_debt_pairs → settle_all_debts → (payer pays) → confirm_settlement
    Creates or reuses an idempotent settlement batch and generates a VietQR for the total.
    If debts change while a batch is pending, the old batch is cancelled and a new one created.

    Args:
        to_member_identifier: Name or UUID of the creditor (the person you owe).
        bank_config_id: Optional bank config UUID to specify which bank account to use.
            If omitted, resolves via: tenant default config → creditor's personal bank info.

    Returns:
        Structured dict: {success, message, data: {batch_id, total_amount, transfer_count,
        to_member_name, status, transfer_content, bank_name, bank_account_number,
        bank_account_name, qr_payload}}.
        The qr_payload is a VietQR EMV string the frontend renders as a QR image.

    After generating: Payer pays via bank app, then call confirm_settlement (by creditor/admin).

    Raises:
        ValueError: If creditor not found or no pending debts exist.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await settlement_tools.settle_all_debts(db, tenant_id, to_member_identifier, bank_config_id)


@mcp.tool()
async def confirm_settlement(batch_id: str) -> dict:
    """Creditor or admin confirms payment was received for a settlement batch.

    WORKFLOW STEP: Called after the payer has transferred money via bank (following settle_all_debts).
    Marks all linked transfers as completed and recalculates both members' balances.

    Args:
        batch_id: UUID of the settlement batch (from settle_all_debts return value).

    Returns:
        Structured dict: {success, message, data: {batch_id, status, total_amount,
        completed_count}}.

    After confirmation: Call get_balance to show updated balances.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await settlement_tools.confirm_settlement(db, tenant_id, batch_id)


@mcp.tool()
async def cancel_settlement(batch_id: str) -> dict:
    """Cancel a pending settlement batch.

    DESTRUCTIVE: Always confirm with user before calling.
    Only works on batches with 'pending' status.

    Args:
        batch_id: UUID of the settlement batch to cancel.

    Returns:
        Structured dict: {success, message, data: {batch_id, status}}.

    Raises:
        ValueError: If batch not found or not in 'pending' status.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await settlement_tools.cancel_settlement(db, tenant_id, batch_id, requester_member_id=member_id)


@mcp.tool()
async def list_settlements(
    status: str | None = None,
) -> dict:
    """List settlement batches for the current tenant.

    Args:
        status: Filter by status ('pending', 'paid', 'cancelled'). Omit for all.

    Returns:
        Structured dict: {success, message, data: {settlements: [{id, from_member_name,
        to_member_name, total_amount, transfer_count, status, created_at, paid_at}]}}.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await settlement_tools.list_settlements(db, tenant_id, status)


@mcp.tool()
async def get_simplified_debts() -> dict:
    """Get pairwise net debts (simplified debts) for the current tenant.

    For each member pair, computes net pending debt by netting transfers in both
    directions. Returns minimal payments needed to clear all debts.

    Returns:
        Structured dict: {success, message, data: {simplified_debts: [
        {from_member_id, to_member_id, from_member_name, to_member_name, net_amount}]}}.

    Also see: get_debt_pairs() for current member's aggregated debts per creditor.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await settlement_tools.get_simplified_debts(db, tenant_id)


@mcp.tool()
async def bulk_create_net_settlements(
    scope: str,
    bank_config_id: str | None = None,
) -> dict:
    """Create net settlement batches for all pairwise net debts.

    For each member pair with a net debt, marks all original pending transfers as
    completed, creates a synthetic transfer for the net amount, and a settlement
    batch with a VietQR code.

    WORKFLOW: get_simplified_debts → bulk_create_net_settlements → (payer pays)

    Args:
        scope: 'self' to settle current member's net debts only.
               'tenant' to settle all net debts (admin/owner only).
        bank_config_id: Optional bank config UUID to specify which bank account to use.
            If omitted, resolves via: tenant default config → creditor's personal bank info.

    Returns:
        Structured dict: {success, message, data: {batches: [{batch_id, from_member_name,
        to_member_name, total_amount, transfer_count, status, transfer_content,
        bank_name, bank_account_number, bank_account_name, qr_payload}]}}.

    Raises:
        ValueError: If scope is invalid or requester lacks permissions.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await settlement_tools.bulk_create_net_settlements(
            db, tenant_id, scope, bank_config_id, requester_member_id=member_id,
        )


# ===== EVENT TOOLS =====


@mcp.tool()
async def create_event(
    title: str,
    description: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    location: str | None = None,
) -> dict:
    """Create a new RSVP/plan event for the group.

    WORKFLOW: create_event → event_vote (per participant) → event_close_voting → event_convert.

    Args:
        title: Short event title (1-200 chars).
        description: Optional details (court, equipment, time).
        start_time: Optional ISO-8601 start datetime (e.g., '2026-10-04T10:00:00Z').
        end_time: Optional ISO-8601 end datetime (must be on or after start_time).
        location: Optional venue name.

    Returns:
        Structured dict: {success, message, data: {event_id, title, status, created_by_name}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await event_tools.create_event(
            db, tenant_id, title, description, start_time, end_time, location,
            requester_member_id=member_id,
        )


@mcp.tool()
async def list_events(status_filter: str | None = None) -> dict:
    """List events for the current tenant.

    Args:
        status_filter: One of 'open', 'voting_closed', 'converted', 'cancelled'. Omit for all.

    Returns:
        Structured dict: {success, message, data: {events: [{id, title, status,
        vote_count, created_by_name, start_time, end_time, location}]}}.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await event_tools.list_events(db, tenant_id, status_filter)


@mcp.tool()
async def event_vote(event_id: str) -> dict:
    """Cast the current member's RSVP vote on an open event. Idempotent — repeating is safe.

    Args:
        event_id: UUID of the target event.

    Returns:
        Structured dict: {success, message, data: {vote_id, event_id, voter_kind, voted_at}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await event_tools.event_vote(db, tenant_id, event_id, requester_member_id=member_id)


@mcp.tool()
async def event_close_voting(event_id: str) -> dict:
    """Close voting on an open event (host or admin only). Required before event_convert.

    Args:
        event_id: UUID of the event.

    Returns:
        Structured dict: {success, message, data: {event_id, status}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await event_tools.event_close_voting(
            db, tenant_id, event_id, requester_member_id=member_id,
        )


@mcp.tool()
async def event_convert(
    event_id: str,
    paid_by_member_id: str,
    category: str,
    total_amount: int,
    split_type: str,
    title: str | None = None,
    line_item_description: str | None = None,
    custom_amounts: dict[str, int] | None = None,
    percentages: dict[str, int] | None = None,
    notes: str | None = None,
) -> dict:
    """Convert a voting-closed event into a shared expense (CashOut).

    WORKFLOW: event_close_voting → event_convert → close_expense (to update balances).
    Voters become the default participant pool.

    Args:
        event_id: UUID of the (closed) event.
        paid_by_member_id: UUID of the member who actually paid.
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'.
        total_amount: Total amount in VND integer (must be > 0).
        split_type: 'equal', 'custom', 'percentage', or 'host_pays_all'.
        title: Optional expense title (defaults to event title).
        line_item_description: Optional line item description.
        custom_amounts: For 'custom', {member_id: vnd_amount}. Must sum to total_amount.
        percentages: For 'percentage', {member_id: percent}. Must sum to 100.
        notes: Optional notes.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, event_id, title, category,
        total_amount, status: 'open', voter_count}}.
        Next: close_expense(cash_out_id) to update balances.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await event_tools.event_convert(
            db, tenant_id, event_id, paid_by_member_id, category,
            total_amount, split_type, title, line_item_description,
            custom_amounts, percentages, notes,
            requester_member_id=member_id,
        )


@mcp.tool()
async def get_or_create_share_token(rotate: bool = False) -> dict:
    """Get the tenant's iCal share token (auto-mints if missing). Admin only.

    The token gates a public, read-only RFC-5545 feed so members can subscribe
    to the group calendar from Google / Apple / Outlook without an account.

    Args:
        rotate: If true, mint a new token (invalidates the old URL).

    Returns:
        Structured dict: {success, message, data: {share_token, rotated}}.

    Raises:
        ValueError: If requester is missing or not an admin/owner.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with get_db() as db:
        return await event_tools.get_or_create_share_token(
            db, tenant_id, rotate, requester_member_id=member_id,
        )


async def health_check(request):
    """Health check endpoint that bypasses auth."""
    return JSONResponse({"status": "healthy", "service": "badminton-mcp"})


# In v2, streamable_http_app() returns a Starlette app whose own built-in lifespan
# already drives the session manager (no manual lifespan override needed). The
# earlier workaround comment about "Starlette mount() does not propagate lifespan"
# only applied to v1 sub-app mounts — v2's returned app is the full Starlette,
# used directly with our extra route + middleware layered on top.
_mcp_app = mcp.streamable_http_app(json_response=True, host="0.0.0.0")
_mcp_app.router.routes.insert(0, Route("/health", health_check))
_mcp_app.add_middleware(ApiKeyMiddleware)


async def value_error_handler(request, exc):
    """Handle ValueErrors (validation/logic failures) with 400 Bad Request."""
    return JSONResponse(
        status_code=400,
        content={"error": str(exc), "type": "bad_request"}
    )


async def general_exception_handler(request, exc):
    """Handle all other unexpected exceptions with 500 Internal Server Error."""
    return JSONResponse(
        status_code=500,
        content={"error": "An unexpected error occurred", "detail": str(exc)}
    )

_mcp_app.add_exception_handler(ValueError, value_error_handler)
_mcp_app.add_exception_handler(Exception, general_exception_handler)

app = _mcp_app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=settings.MCP_PORT,
    )
