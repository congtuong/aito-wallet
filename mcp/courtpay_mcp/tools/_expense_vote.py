"""Participant votes on a pending shared expense."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.models.cash_out import CashOutApproval
from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.tools._response import ok


async def cast_expense_vote(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    requester_member_id: str | None,
    decision: str,
) -> dict[str, Any]:
    """Record an approve/reject vote and apply the majority transition."""
    if decision not in ("approve", "reject"):
        raise ValueError("Decision must be 'approve' or 'reject'.")
    if not requester_member_id:
        raise ValueError("Access denied: a member context is required to vote.")

    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)
    requester_uuid = uuid.UUID(requester_member_id)

    repo = CashOutRepo(db)
    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")
    if cash_out.status != "pending_approval":
        raise ValueError(f"Cannot vote on an expense with status: {cash_out.status}")

    member_totals, _ = await repo._load_line_splits(cash_out_uuid)
    voters = {member_id for member_id, amount in member_totals.items() if amount > 0}
    if requester_uuid not in voters:
        raise ValueError("Access denied: only participants with a share can vote.")

    stmt = select(CashOutApproval).where(
        CashOutApproval.cash_out_id == cash_out_uuid,
        CashOutApproval.member_id == requester_uuid,
    )
    approval = (await db.execute(stmt)).scalar_one_or_none()
    if approval:
        approval.decision = decision
    else:
        db.add(
            CashOutApproval(
                cash_out_id=cash_out_uuid,
                member_id=requester_uuid,
                decision=decision,
            )
        )
    await db.flush()

    voters_count, approvals, rejections = await repo.approval_state(cash_out_uuid)
    required = voters_count // 2 + 1 if voters_count else 0

    if decision == "approve" and approvals >= required:
        await repo.close_and_update_balances(cash_out_uuid, tenant_uuid)
        status = "closed"
    elif decision == "reject" and rejections >= required:
        cash_out.status = "cancelled"
        await db.flush()
        status = "cancelled"
    else:
        status = "pending_approval"

    from courtpay_mcp.services.notifications import (
        notify_cash_out_closed,
        revoke_for_target,
        settle_for_member,
    )

    if status == "closed":
        await notify_cash_out_closed(db, cash_out)
    await settle_for_member(db, requester_uuid, "cash_out", cash_out.id)
    if status in ("closed", "cancelled"):
        await revoke_for_target(db, "cash_out", cash_out.id)

    await db.commit()
    return ok(
        "Vote recorded",
        {
            "cash_out_id": str(cash_out.id),
            "status": status,
            "approvals_required": required,
            "approvals_count": approvals,
            "rejections_count": rejections,
        },
    )
