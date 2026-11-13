"""Run one action under the target's lock.

The token gives identity, never authority: each executor hands the decision to
the service that already owns the rule (``cast_vote``, ``confirm_receipt``,
``reject``), after locking the target so the digest cannot go stale between the
check and the write.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut
from courtpay.models.notification_action_token import NotificationActionToken
from courtpay.models.settlement import SettlementBatch
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.notifications.actions import digest


class ActionInvalid(Exception):
    """The token, its actor, or the target state no longer allow the action."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


_LOCK_MODEL = {
    "cash_out": CashOut,
    "settlement": SettlementBatch,
    "transfer": Transfer,
}


async def _lock_target(session: AsyncSession, target_type: str, target_id: uuid.UUID):
    model = _LOCK_MODEL[target_type]
    return (
        await session.execute(
            select(model)
            .where(model.id == target_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()


async def _live_actor(
    session: AsyncSession, row: NotificationActionToken
) -> TenantMember:
    actor = await session.get(TenantMember, row.member_id)
    if actor is None or actor.tenant_id != row.tenant_id:
        raise ActionInvalid("action_actor_invalid", "Member not found")
    if actor.archived_at is not None:
        raise ActionInvalid("action_actor_invalid", "Member is archived")
    return actor


async def _execute_cash_out(session, actor, row) -> dict:
    from courtpay.services.cash_outs.service import CashOutService

    decision = "approve" if row.action == "approve" else "reject"
    cash_out = await CashOutService(session).cast_vote(
        row.target_id, actor.id, decision
    )
    return {"target_status": cash_out.status, "decision": decision}


async def _execute_transfer(session, actor, row) -> dict:
    from courtpay.services.payments.service import PaymentService
    from courtpay.services.payments.sepay import SePayParser
    from courtpay.services.settlements.port import confirm_receipt

    if row.action == "approve":
        transfer = await confirm_receipt(session, actor, transfer_id=row.target_id)
        return {"target_status": transfer.status, "decision": "approve"}

    service = PaymentService(session, SePayParser(), cache=None, queue=None)
    transfer = await service.reject(actor.tenant_id, row.target_id, actor.id)
    return {"target_status": transfer.status, "decision": "reject"}


async def _execute_settlement(session, actor, row) -> dict:
    from courtpay.services.settlements.port import confirm_receipt

    batch = await confirm_receipt(session, actor, batch_id=row.target_id)
    return {"target_status": batch.status, "decision": "confirm"}


_EXECUTORS = {
    ("cash_out", "approve"): _execute_cash_out,
    ("cash_out", "reject"): _execute_cash_out,
    ("transfer", "approve"): _execute_transfer,
    ("transfer", "reject"): _execute_transfer,
    ("settlement", "confirm"): _execute_settlement,
}


async def execute(session: AsyncSession, row: NotificationActionToken) -> dict:
    """Validate and perform the action this token represents."""
    actor = await _live_actor(session, row)
    target = await _lock_target(session, row.target_type, row.target_id)
    if target is None:
        raise ActionInvalid("action_target_closed", "Target not found")

    current = await digest.digest_for(session, row.target_type, row.target_id)
    if current != row.terms_digest:
        raise ActionInvalid(
            "action_superseded", "The terms changed since this message was sent"
        )

    executor = _EXECUTORS.get((row.target_type, row.action))
    if executor is None:
        raise ActionInvalid("action_token_invalid", "Unknown action")
    return await executor(session, actor, row)
