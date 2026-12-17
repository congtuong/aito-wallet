"""Closing an expense.

Settling the expense and settling up the transfers it creates.
"""
from __future__ import annotations

from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._authorization import is_tenant_admin, require_active_member
from courtpay_mcp.tools._response import ok
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any
import uuid

async def _authorize_expense_close(
    db: AsyncSession,
    cash_out,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
) -> bool:
    """RBAC guard: creator, payer, or an admin/owner may close an expense.

    Returns True when the requester is an admin/owner, who may override the
    participant approval threshold.
    """
    if not requester_member_id:
        return False
    denial = "Access denied: only the creator, payer, or admins/owners can close this expense."
    requester_member = await require_active_member(
        MemberRepo(db), tenant_uuid, requester_member_id, denial
    )
    requester_uuid = requester_member.id
    is_admin = is_tenant_admin(requester_member, tenant_uuid)
    if cash_out.created_by == requester_uuid or cash_out.paid_by == requester_uuid:
        return is_admin
    if not is_admin:
        raise ValueError(denial)
    return True

def _build_transfer_list(transfers, member_names: dict) -> list[dict]:
    """Build the transfer payload of a closed expense."""
    return [
        {
            "id": str(t.id),
            "from_name": member_names.get(t.from_member_id, "Unknown"),
            "to_name": member_names.get(t.to_member_id, "Unknown"),
            "amount": t.amount,
        }
        for t in transfers
    ]

async def close_expense(
    db: AsyncSession,
    cash_out_id: str,
    tenant_id: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Close an expense and update member balances.

    Args:
        db: Database session
        cash_out_id: CashOut UUID as string
        tenant_id: Tenant UUID as string for authorization
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with closed expense data and transfers
    """
    from sqlalchemy import select as sa_select
    from courtpay_mcp.models.transfer import Transfer

    repo = CashOutRepo(db)
    member_repo = MemberRepo(db)
    cash_out_uuid = uuid.UUID(cash_out_id)
    tenant_uuid = uuid.UUID(tenant_id)

    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: only the creator, payer, or admin/owner can close an
    # expense; a non-admin still needs the participant approval threshold.
    is_admin_override = await _authorize_expense_close(
        db, cash_out, tenant_uuid, requester_member_id
    )

    try:
        cash_out = await repo.close_and_update_balances(
            cash_out_uuid, tenant_uuid, allow_override=is_admin_override
        )
        from courtpay_mcp.services.notifications import (
            notify_cash_out_closed,
            revoke_for_target,
            settle_for_member,
        )

        await notify_cash_out_closed(db, cash_out)
        if requester_member_id:
            await settle_for_member(
                db, uuid.UUID(requester_member_id), "cash_out", cash_out.id
            )
        await revoke_for_target(db, "cash_out", cash_out.id)
        await db.commit()
    except ValueError:
        await db.rollback()
        raise

    # Resolve member names for transfers
    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    # Fetch created transfers
    stmt = sa_select(Transfer).where(Transfer.cash_out_id == cash_out_uuid)
    result = await db.execute(stmt)
    transfers = list(result.scalars().all())

    transfer_list = _build_transfer_list(transfers, member_names)

    return ok(
        "Expense closed, balances updated",
        {
            "cash_out_id": str(cash_out.id),
            "status": "closed",
            "transfers": transfer_list,
        },
    )
