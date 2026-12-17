"""Participant votes on a pending shared expense."""

from courtpay_mcp import backend
from courtpay_mcp.tools._expense_detail import approval_tally, cash_out_path
from courtpay_mcp.tools._response import ok


async def cast_expense_vote(
    tenant_id: str,
    cash_out_id: str,
    requester_member_id: str,
    decision: str,
) -> dict:
    if decision not in ("approve", "reject"):
        raise ValueError("Decision must be 'approve' or 'reject'.")
    row = await backend.request(
        "POST",
        f"{cash_out_path(tenant_id, cash_out_id)}/{decision}",
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok(
        "Vote recorded",
        {"cash_out_id": row["id"], "status": row["status"], **approval_tally(row)},
    )
