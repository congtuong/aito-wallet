"""MCP adapters for bank QR generation and payment reviews."""

from uuid import UUID

from courtpay_mcp import backend
from courtpay_mcp.tools._response import ok


_QR_FIELDS = (
    "transfer_id",
    "amount",
    "paid_amount",
    "remaining_amount",
    "description",
    "transfer_content",
    "status",
    "from_member_name",
    "to_member_name",
    "bank_name",
    "bank_bin",
    "bank_account_number",
    "bank_account_name",
    "qr_payload",
)


async def generate_bank_transfer_qr(
    tenant_id: str,
    transfer_id: str,
    *,
    requester_member_id: str | None = None,
) -> dict:
    """Return the backend's QR for the transfer's remaining amount."""
    qr = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/payments/bank-transfer-requests",
        json={"transfer_id": transfer_id},
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok("Bank transfer QR generated", {key: qr[key] for key in _QR_FIELDS})


async def _review(
    tenant_id: str,
    payment_id: str,
    requester_member_id: str,
    action: str,
    message: str,
) -> dict:
    payment = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/payments/{UUID(payment_id)}/{action}",
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok(message, {key: payment[key] for key in ("id", "status", "amount")})


async def request_payment_review(
    tenant_id: str, payment_id: str, *, requester_member_id: str
) -> dict:
    """Ask the receiver to review a payment."""
    return await _review(
        tenant_id,
        payment_id,
        requester_member_id,
        "request-review",
        "Payment review requested",
    )


async def approve_payment_review(
    tenant_id: str, payment_id: str, *, requester_member_id: str
) -> dict:
    """Confirm receipt of the payment."""
    return await _review(
        tenant_id, payment_id, requester_member_id, "approve", "Payment approved"
    )


async def reject_payment_review(
    tenant_id: str, payment_id: str, *, requester_member_id: str
) -> dict:
    """Reject the payment review."""
    return await _review(
        tenant_id, payment_id, requester_member_id, "reject", "Payment rejected"
    )
