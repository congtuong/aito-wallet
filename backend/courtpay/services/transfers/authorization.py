"""Who may confirm or reject a payment.

One rule for the JWT route, the token route and the batch-confirm engine.
The topup exception is deliberate: a topup has no sender, so ``to_member_id``
is the member who paid money *into* the group — the depositor. Letting them
confirm (or reject) it would let a payer vouch for their own cash, so a topup
is staff-only.
"""

from __future__ import annotations

import uuid

from courtpay.models.settlement import SettlementBatch
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.shared.roles import is_staff


class PermissionDenied(ValueError):
    """The actor is not allowed to perform this decision (HTTP 403)."""


def _assert_can_confirm_topup(
    transfer: Transfer, actor: TenantMember, actor_id: uuid.UUID
) -> None:
    if not is_staff(actor.role):
        raise PermissionDenied("Only an admin can confirm a topup payment")
    if transfer.to_member_id == actor_id:
        raise PermissionDenied("A payer cannot confirm their own topup")


def assert_can_confirm_transfer(
    transfer: Transfer, actor: TenantMember, actor_id: uuid.UUID
) -> None:
    """Raise unless *actor* may confirm this transfer."""
    if transfer.from_member_id is None:
        _assert_can_confirm_topup(transfer, actor, actor_id)
        return
    if transfer.to_member_id != actor_id and not is_staff(actor.role):
        raise PermissionDenied(
            "Only the receiver or an admin can approve the payment review"
        )


def assert_can_reject_transfer(
    transfer: Transfer, actor: TenantMember, actor_id: uuid.UUID
) -> None:
    """Refusing money is the same authority as accepting it."""
    assert_can_confirm_transfer(transfer, actor, actor_id)


def assert_can_confirm_batch(
    batch: SettlementBatch, actor: TenantMember, actor_id: uuid.UUID
) -> None:
    """Raise unless *actor* may confirm receipt on this settlement batch."""
    if batch.from_member_id is None:
        if not is_staff(actor.role):
            raise PermissionDenied("Only an admin can confirm this settlement")
        return
    if batch.to_member_id != actor_id and not is_staff(actor.role):
        raise PermissionDenied("Only the receiver or an admin can confirm settlement")
