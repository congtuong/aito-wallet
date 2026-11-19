"""Run one action inside a single transaction with a fixed lock order.

Token identity is not authority: each executor hands the decision to the
service that owns the rule (``cast_vote``, ``confirm_receipt``, ``reject``).

Order — the only one every writer uses (see ``shared/locks.py``):

    pair advisory lock -> target row -> token row

Everything is revalidated *after* those locks: a token two clicks of the same
button resolved to the same snapshot is consumed exactly once, and the terms
digest is compared against the locked target, not a stale read.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut
from courtpay.models.event import Event
from courtpay.models.notification_action_token import NotificationActionToken
from courtpay.models.settlement import SettlementBatch
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.notifications.actions import digest, tokens
from courtpay.shared.locks import lock_pair
from courtpay.shared.time import now_naive_utc


class ActionInvalid(Exception):
    """The token, its actor, or the target state no longer allow the action."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


_TARGET_MODEL = {
    "cash_out": CashOut,
    "settlement": SettlementBatch,
    "transfer": Transfer,
    "event": Event,
}

#: The two members whose pair lock serialises this target's writers.
_TARGET_PAIR = {
    "cash_out": (CashOut.paid_by, CashOut.created_by),
    "settlement": (SettlementBatch.from_member_id, SettlementBatch.to_member_id),
    "transfer": (Transfer.from_member_id, Transfer.to_member_id),
    # An event has no debt pair; keying the lock on its creator serialises the
    # roster writers for that event without inventing a counterparty.
    "event": (Event.created_by_member_id, Event.created_by_member_id),
}

_TERMINAL = {"closed", "cancelled", "completed", "rejected", "paid"}


async def _pair_ids(
    session: AsyncSession, target_type: str, target_id: uuid.UUID
) -> tuple[uuid.UUID, uuid.UUID | None, uuid.UUID | None]:
    """The pair a target belongs to, read without a lock only to order locks."""
    model = _TARGET_MODEL[target_type]
    first, second = _TARGET_PAIR[target_type]
    row = (
        await session.execute(
            select(model.tenant_id, first, second).where(model.id == target_id)
        )
    ).one_or_none()
    if row is None:
        raise ActionInvalid("action_target_closed", "Target not found")
    return row[0], row[1], row[2]


async def _lock_target(session: AsyncSession, target_type: str, target_id: uuid.UUID):
    model = _TARGET_MODEL[target_type]
    return (
        await session.execute(
            select(model)
            .where(model.id == target_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()


async def _lock_token(
    session: AsyncSession, row_id: uuid.UUID
) -> NotificationActionToken | None:
    return (
        await session.execute(
            select(NotificationActionToken)
            .where(NotificationActionToken.id == row_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()


def _revalidate(token: str, row: NotificationActionToken) -> None:
    if not tokens.signature_matches(token, row):
        raise ActionInvalid("action_token_invalid", "Unknown action link")
    if row.revoked_at is not None or row.used_at is not None:
        raise ActionInvalid("action_already_used", "This action was already handled")
    if row.expires_at < now_naive_utc():
        raise ActionInvalid("action_token_expired", "This action link has expired")


async def _live_actor(
    session: AsyncSession, member_id: uuid.UUID, tenant_id: uuid.UUID
) -> TenantMember:
    actor = await session.get(TenantMember, member_id)
    if actor is None or actor.tenant_id != tenant_id:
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


async def _refresh_pair_balances(session, transfer) -> None:
    """The link path bypasses PaymentService, so refresh both balances here."""
    from courtpay.services.members.balance import recalculate

    await recalculate(session, transfer.to_member_id)
    if transfer.from_member_id:
        await recalculate(session, transfer.from_member_id)


async def _execute_transfer(session, actor, row) -> dict:
    from courtpay.services.payments.sepay import SePayParser
    from courtpay.services.payments.service import PaymentService
    from courtpay.services.settlements.port import confirm_receipt

    if row.action == "approve":
        transfer = await confirm_receipt(session, actor, transfer_id=row.target_id)
        await _refresh_pair_balances(session, transfer)
        return {"target_status": transfer.status, "decision": "approve"}

    service = PaymentService(session, SePayParser(), cache=None, queue=None)
    transfer = await service.reject(actor.tenant_id, row.target_id, actor.id)
    return {"target_status": transfer.status, "decision": "reject"}


async def _execute_settlement(session, actor, row) -> dict:
    from courtpay.services.settlements.port import confirm_receipt

    batch = await confirm_receipt(session, actor, batch_id=row.target_id)
    return {"target_status": batch.status, "decision": "confirm"}


async def _execute_event(session, actor, row) -> dict:
    """Record the RSVP through the service that owns the open-event rule."""
    from fastapi import HTTPException

    from courtpay.services.events import votes

    if actor.user_id is None:
        # The vote route requires a verified account; a ghost must not get a
        # working link through the email path either.
        raise ActionInvalid("action_actor_invalid", "Event RSVP needs an account")
    vote_kind = "yes" if row.action == "join" else "no"
    try:
        await votes.cast_vote(
            session,
            event_id=row.target_id,
            voter_member=actor,
            vote_kind=vote_kind,
        )
    except HTTPException as exc:
        raise ActionInvalid("action_target_closed", str(exc.detail)) from exc
    event = await session.get(Event, row.target_id)
    return {
        "target_status": event.status if event is not None else "open",
        "decision": vote_kind,
    }


_EXECUTORS = {
    ("cash_out", "approve"): _execute_cash_out,
    ("cash_out", "reject"): _execute_cash_out,
    ("transfer", "approve"): _execute_transfer,
    ("transfer", "reject"): _execute_transfer,
    ("settlement", "confirm"): _execute_settlement,
    ("event", "join"): _execute_event,
    ("event", "decline"): _execute_event,
}


async def execute(session: AsyncSession, token: str) -> dict:
    """Consume ``token`` and perform its action, exactly once.

    The caller commits; anything raised rolls the whole decision back.
    """
    row_id = tokens.token_row_id(token)
    if row_id is None:
        raise ActionInvalid("action_token_invalid", "Unknown action link")

    # Unlocked reads only tell us which locks to take, in order.
    probe = await session.get(NotificationActionToken, row_id)
    if probe is None:
        raise ActionInvalid("action_token_invalid", "Unknown action link")
    tenant_id, from_id, to_id = await _pair_ids(
        session, probe.target_type, probe.target_id
    )

    await lock_pair(session, tenant_id, from_id, to_id)
    await _lock_target(session, probe.target_type, probe.target_id)
    row = await _lock_token(session, row_id)
    if row is None:
        raise ActionInvalid("action_token_invalid", "Unknown action link")
    _revalidate(token, row)

    actor = await _live_actor(session, row.member_id, row.tenant_id)

    current = await digest.digest_for(session, row.target_type, row.target_id)
    if current != row.terms_digest:
        raise ActionInvalid(
            "action_superseded", "The terms changed since this message was sent"
        )

    executor = _EXECUTORS.get((row.target_type, row.action))
    if executor is None:
        raise ActionInvalid("action_token_invalid", "Unknown action")
    # Spend the token first: the decision's own service settles the member's
    # remaining links, and it must not revoke the row that is being executed.
    row.used_at = now_naive_utc()
    result = await executor(session, actor, row)

    from courtpay.services.notifications.actions import store

    await store.settle_for_member(
        session, row.member_id, row.target_type, row.target_id
    )
    if result["target_status"] in _TERMINAL:
        await store.revoke_for_target(session, row.target_type, row.target_id)
    return result
