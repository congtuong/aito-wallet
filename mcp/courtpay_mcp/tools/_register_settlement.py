"""MCP tools for the settlement domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.settlement_tools``.
"""

from courtpay_mcp.tenant_context import get_tenant_id
from courtpay_mcp.tools import settlement_tools
from courtpay_mcp.tools._registration import mcp_tool


@mcp_tool
async def get_my_debts_by_creditor() -> dict:
    """Get what the current member still owes, grouped by creditor.

    Only their own outgoing obligations: pending / progressing / partially_paid
    transfers summed by leftover amount. What others owe them is not listed;
    use get_pairwise_debts() for the group's pairwise net.

    Returns:
        Structured dict: {success, message, data: {total_remaining,
        creditors: [{to_member_id, to_member_name, remaining_amount,
        transfer_count}]}}.

    Also see: settle_all_debts() to pay one creditor, get_pairwise_debts()
    for the whole group.
    """
    return await settlement_tools.get_my_debts_by_creditor(get_tenant_id())


@mcp_tool
async def get_debts_owed_to_me() -> dict:
    """Get what other members still owe the current member, grouped by debtor.

    Only incoming obligations: pending / progressing / partially_paid
    transfers summed by leftover amount. What the current member owes others
    is listed by get_my_debts_by_creditor().

    Returns:
        Structured dict: {success, message, data: {total_remaining,
        debtors: [{from_member_id, from_member_name, remaining_amount,
        transfer_count}]}}.

    Also see: settle_all_debts_from_debtor() to create one settlement QR for
    a debtor, get_pairwise_debts() for the group's pairwise net.
    """
    return await settlement_tools.get_debts_owed_to_me(get_tenant_id())


@mcp_tool
async def settle_all_debts(
    to_member_identifier: str,
    bank_config_id: str | None = None,
) -> dict:
    """Settle ALL debts to one creditor in a single batch payment with a VietQR code.

    WORKFLOW: get_my_debts_by_creditor → settle_all_debts → (payer pays) → confirm_settlement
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
    return await settlement_tools.settle_all_debts(
        get_tenant_id(), to_member_identifier, bank_config_id
    )


@mcp_tool
async def settle_all_debts_from_debtor(
    from_member_identifier: str,
    bank_config_id: str | None = None,
) -> dict:
    """Create ONE settlement batch and QR when a debtor owes the caller.

    Use this when the user is the creditor and asks for a payment QR for a
    member who owes them money. It settles ALL pending debts that debtor owes
    the caller in one batch — never create one QR per transfer.

    WORKFLOW: get_debts_owed_to_me → settle_all_debts_from_debtor → (debtor pays) → confirm_settlement
    Creates or reuses an idempotent settlement batch and generates a VietQR for the total.

    Args:
        from_member_identifier: Name or UUID of the debtor (the person who
            owes the current member).
        bank_config_id: Optional bank config UUID to specify which bank account to use.
            If omitted, resolves via: tenant default config → caller's bank info.

    Returns:
        Structured dict: {success, message, data: {batch_id, total_amount, transfer_count,
        from_member_name, to_member_name, status, transfer_content, bank_name,
        bank_account_number, bank_account_name, qr_payload}}.

    Raises:
        ValueError: If debtor not found or no pending debts exist.
    """
    return await settlement_tools.settle_all_debts_from_debtor(
        get_tenant_id(), from_member_identifier, bank_config_id
    )


@mcp_tool
async def confirm_settlement(batch_id: str) -> dict:
    """Creditor or admin confirms payment was received for a settlement batch.

    WORKFLOW STEP: Only call after the user explicitly says they received the
    money AND confirms a separate receipt preview showing the batch, payer and
    remaining amount. NEVER call this immediately after creating a QR/batch;
    creating the QR leaves the batch pending until the debt is paid and receipt
    is confirmed.

    Marks all linked transfers as completed and recalculates both members' balances.

    Args:
        batch_id: UUID of the settlement batch (from settle_all_debts return value).

    Returns:
        Structured dict: {success, message, data: {batch_id, status, total_amount,
        completed_count}}.

    After confirmation: Call get_balance to show updated balances.
    """
    return await settlement_tools.confirm_settlement(get_tenant_id(), batch_id)


@mcp_tool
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
    return await settlement_tools.cancel_settlement(get_tenant_id(), batch_id)


@mcp_tool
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
    return await settlement_tools.list_settlements(get_tenant_id(), status)


@mcp_tool
async def get_pairwise_debts() -> dict:
    """Get pairwise net debts for the current tenant ("ai nợ ai").

    For each member pair, nets open transfers in both directions, counting
    pending, progressing and partially_paid only (a partial payment
    contributes its leftover). Opposite directions cancel inside the pair, so
    total_amount is pairwise net, NOT the sum of open transfers per status.

    Returns:
        Structured dict: {success, message, data: {definition, total_amount,
        pairs: [{from_member_id, to_member_id, from_member_name,
        to_member_name, net_amount}]}}.

    Also see: get_my_debts_by_creditor() for what the current member owes each
    creditor, get_open_transfers_by_status() for per-status open totals, and
    bulk_create_net_settlements() to turn these pairs into transfers (it writes).
    """
    return await settlement_tools.get_pairwise_debts(get_tenant_id())


@mcp_tool
async def bulk_create_net_settlements(
    scope: str,
    bank_config_id: str | None = None,
) -> dict:
    """Create net settlement batches for all pairwise net debts.

    For each member pair with a net debt, marks all original pending transfers as
    completed, creates a synthetic transfer for the net amount, and a settlement
    batch with a VietQR code.

    WORKFLOW: get_pairwise_debts → bulk_create_net_settlements → (payer pays)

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
    return await settlement_tools.bulk_create_net_settlements(
        get_tenant_id(), scope, bank_config_id
    )
