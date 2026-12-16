"""MCP tools for the payment domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.payment_tools``.
"""

from courtpay_mcp.server import current_db
from courtpay_mcp.tools._registration import mcp_tool
from courtpay_mcp.tenant_context import get_member_id, get_tenant_id
from courtpay_mcp.tools import payment_tools





@mcp_tool
async def generate_bank_transfer_qr(transfer_id: str) -> dict:
    """Generate a VietQR code for ONE specific PENDING transfer.

    Use this ONLY when the user points at one transfer ("QR của khoản chuyển
    khoản này", "QR transfer <id>"). If the user names a person and asks for a
    QR ("gửi QR cho X"), call settle_all_debts(to_member_identifier=X) instead
    — it returns one batch with one QR. NEVER loop this tool over a transfer
    list: one turn produces one QR.

    WORKFLOW: generate_bank_transfer_qr → (payer pays) → request_payment_review → approve_payment_review
    Bank account is resolved automatically: tenant default config → receiver's personal bank info.

    Args:
        transfer_id: UUID of the single PENDING transfer.

    Returns:
        Structured dict: {success, message, data: {transfer_id, amount, description,
        transfer_content, status, bank_bin, bank_account_number, bank_account_name, qr_payload}}.
        The qr_payload is a VietQR image URL rendered by the frontend.

    After generating: Payer pays via bank app, then call request_payment_review to signal payment sent.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await payment_tools.generate_bank_transfer_qr(db, tenant_id, transfer_id)


@mcp_tool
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
    async with current_db() as db:
        return await payment_tools.request_payment_review(db, tenant_id, payment_id, requester_member_id=member_id)


@mcp_tool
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
    async with current_db() as db:
        return await payment_tools.approve_payment_review(db, tenant_id, payment_id, requester_member_id=member_id)


@mcp_tool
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
    async with current_db() as db:
        return await payment_tools.reject_payment_review(db, tenant_id, payment_id, requester_member_id=member_id)
