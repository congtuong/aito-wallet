"""The checks a transfer must pass.

Leaf module: the transfer service imports these, never the other way
round.
"""

from __future__ import annotations

import uuid
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer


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
        "expired",
    }:
        raise ValueError(f"Invalid transfer status: {status}")


def _assert_transfer_deletable(transfer: Transfer) -> None:
    """Ensure a transfer is a manual (non-webhook settled) transfer."""
    if transfer.settled_by_webhook_id is not None or transfer.source != "manual":
        raise ValueError(
            "Cannot delete a transfer settled via webhook or automatic source of truth"
        )


def _assert_actor_in_tenant(tenant_id: uuid.UUID, actor: TenantMember | None) -> None:
    """Ensure the actor exists in the tenant and is not archived."""
    if actor is None or actor.tenant_id != tenant_id:
        raise ValueError("Member not found")
    if actor.archived_at is not None:
        raise ValueError("Member is archived")


def _is_transfer_update_allowed(
    transfer: Transfer,
    actor: TenantMember,
    actor_member_id: uuid.UUID,
) -> bool:
    """Whether the actor is the sender, the receiver, or an admin/owner."""
    is_sender = transfer.from_member_id == actor_member_id
    is_receiver = transfer.to_member_id == actor_member_id
    is_admin = actor.role in ("admin", "owner", "tenant_admin")
    return is_sender or is_receiver or is_admin
