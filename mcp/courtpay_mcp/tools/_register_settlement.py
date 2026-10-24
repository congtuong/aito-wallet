"""MCP tools for the settlement domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.settlement_tools``.
"""

from courtpay_mcp.server import current_db, mcp
from courtpay_mcp.tenant_context import get_member_id, get_tenant_id
from courtpay_mcp.tools import settlement_tools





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
    async with current_db() as db:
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
    async with current_db() as db:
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
    async with current_db() as db:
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
    async with current_db() as db:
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
    async with current_db() as db:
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
    async with current_db() as db:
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
    async with current_db() as db:
        return await settlement_tools.bulk_create_net_settlements(
            db, tenant_id, scope, bank_config_id, requester_member_id=member_id,
        )
