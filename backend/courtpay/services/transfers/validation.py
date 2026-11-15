"""The checks a transfer must pass.

Leaf module: the transfer service imports these, never the other way
round.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from courtpay.shared.roles import is_staff
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.shared.money import assert_amount_within_limits

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


def _assert_transfer_completable(transfer: Transfer) -> None:
    """Ensure a transfer may be completed."""
    if transfer.status not in ["pending", "progressing"]:
        raise ValueError(f"Cannot complete transfer with status: {transfer.status}")


def _assert_transfer_update_allowed(
    transfer: Transfer | None, tenant_id: uuid.UUID
) -> None:
    """Ensure a transfer exists in the tenant and is editable."""
    if transfer is None or transfer.tenant_id != tenant_id:
        raise ValueError("Transfer not found")

    if transfer.source != "manual" or transfer.settled_by_webhook_id is not None:
        raise ValueError(
            "Only manual transfers can be updated. Transfers settled by a "
            "payment webhook are an immutable source of truth."
        )


def _assert_valid_amount(amount: int) -> None:
    """A transfer moves a positive number of VND.

    No negative or zero amount reaches the ledger: ``amount`` is summed into
    the debit/credit of two members, so a negative value silently flips the
    direction of the debt (and can mint a balance).
    """
    if amount <= 0:
        raise ValueError("Transfer amount must be greater than 0")
    assert_amount_within_limits(amount, label="Transfer amount")


def _assert_valid_transfer_participants(
    from_id: uuid.UUID | None,
    to_id: uuid.UUID,
    created_by: uuid.UUID | None,
) -> None:
    """Ensure the transfer's sender, receiver and creator are consistent."""
    if from_id is not None and from_id == to_id:
        raise ValueError("Cannot transfer to oneself")

    if from_id is None and created_by is None:
        raise ValueError("created_by is required when from_id is None")


def _assert_valid_transfer_status(status: str) -> None:
    """Ensure the transfer status is one of the known states."""
    if status not in {
        "pending",
        "progressing",
        "partially_paid",
        "completed",
        "cancelled",
    }:
        raise ValueError(f"Invalid transfer status: {status}")


def _assert_transfer_deletable(transfer: Transfer) -> None:
    """Ensure a transfer is a manual (non-webhook settled) transfer."""
    if transfer.settled_by_webhook_id is not None or transfer.source != "manual":
        raise ValueError(
            "Cannot delete a transfer settled via webhook or automatic source of truth"
        )


async def _assert_members_in_tenant(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    member_ids: list[uuid.UUID],
) -> None:
    """Every party must be a live (non-archived) member of this tenant.

    Without this, a payload could name a member of another tenant: the row
    would be written under the attacker's tenant, but the balance
    recalculation is member-scoped, so the foreign member's balance changed
    with no visible record in their own tenant.
    """
    from sqlalchemy import select

    wanted = {mid for mid in member_ids if mid is not None}
    if not wanted:
        return

    result = await session.execute(
        select(TenantMember).where(TenantMember.id.in_(wanted))
    )
    found = {member.id: member for member in result.scalars()}

    for member_id in wanted:
        member = found.get(member_id)
        if member is None or member.tenant_id != tenant_id:
            raise ValueError("Member not found in this tenant")
        if member.archived_at is not None:
            raise ValueError("Cannot transfer to or from an archived member")


def _assert_actor_in_tenant(tenant_id: uuid.UUID, actor: TenantMember | None) -> None:
    """Ensure the actor exists in the tenant and is not archived."""
    if actor is None or actor.tenant_id != tenant_id:
        raise ValueError("Member not found")
    if actor.archived_at is not None:
        raise ValueError("Member is archived")


#: The statuses that settle or refuse a debt. Only the receiver (the member
#: who is owed) or an admin may move a transfer into one of them.
APPROVAL_STATUSES = frozenset({"completed", "rejected"})

#: Statuses a transfer may be approved or refused from.
APPROVABLE_STATUSES = frozenset({"pending", "progressing"})


def _is_transfer_admin(actor: TenantMember) -> bool:
    return is_staff(actor.role)


def _assert_transfer_changes_allowed(
    transfer: Transfer,
    actor: TenantMember,
    actor_member_id: uuid.UUID,
    *,
    amount: int | None,
    status: str | None,
) -> None:
    """Gate the fields whose change moves money.

    A debt is agreed between two people, so the debtor cannot settle it, shrink
    it, or re-open it on their own — that is the accountant's signature the
    review flow exists to collect. Non-admins may:

    - edit the description (cosmetic);
    - as the **receiver**, approve or refuse a pending/progressing transfer.

    Everything else — the amount, and every other status transition — needs an
    admin/owner. Without this, the sender could PATCH their own pending debt to
    ``completed`` (erasing it) or to ``amount = 1`` (erasing most of it), which
    bypassed ``/payments/{id}/approve`` entirely.
    """
    if _is_transfer_admin(actor):
        return

    is_sender = transfer.from_member_id == actor_member_id
    is_receiver = transfer.to_member_id == actor_member_id
    if not (is_sender or is_receiver):
        raise ValueError(
            "Access denied: only the sender, receiver, or admins/owners "
            "can update transfers."
        )

    if amount is not None:
        raise ValueError(
            "Access denied: only admins/owners can change a transfer amount."
        )

    if status is not None:
        # A topup's ``to_member_id`` is its payer, so there is no second
        # party to approve it: only an admin may settle it.
        if transfer.from_member_id is None:
            raise ValueError(
                "Access denied: only an admin can settle a topup transfer."
            )
        if not is_receiver:
            raise ValueError(
                "Access denied: only the receiver can approve or refuse a "
                "transfer. The payer can request a review instead."
            )
        if status == "rejected" and (
            transfer.split_id is not None or transfer.cash_out_id is not None
        ):
            # A manual request can be refused — the two members never agreed
            # to it. An expense share was already approved by the group, so a
            # refusal must not erase the debt it represents.
            raise ValueError(
                "This debt comes from an approved shared expense and cannot "
                "be refused. If the payment did not arrive, keep the debt "
                "open or ask an admin to adjust the expense."
            )
        if transfer.status not in APPROVABLE_STATUSES:
            raise ValueError(
                f"Cannot {status} a transfer with status: {transfer.status}"
            )
        if status not in APPROVAL_STATUSES:
            raise ValueError(
                f"Access denied: the receiver may only approve (completed) or "
                f"refuse (rejected) a transfer, not set {status}."
            )
