"""Changing and deleting a transfer."""

from __future__ import annotations

import uuid
from sqlalchemy import select
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.shared.time import now_utc
from courtpay.services.transfers.recalculate import recalculate
from courtpay.services.transfers.locking import load_locked_transfer
from courtpay.shared.activity import log_activity
from courtpay.shared.locks import lock_pair
from courtpay.services.transfers.validation import (
    _assert_actor_in_tenant,
    _assert_valid_amount,
    _assert_transfer_deletable,
    _assert_transfer_update_allowed,
    _assert_transfer_changes_allowed,
)


class TransferUpdatesMixin:
    """Changing and deleting a transfer."""

    async def update(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        actor_member_id: uuid.UUID,
        amount: int | None = None,
        description: str | None = None,
        status: str | None = None,
    ) -> Transfer:
        """Update a manual transfer's amount, description, or status.

        Only manual transfers are editable. A transfer that a bank
        webhook matched is an immutable source of truth — editing it would
        contradict the payment record the webhook created it from.

        The sender, the receiver, or an admin/owner may edit. Balances of
        both sides are recalculated afterwards, because the balance of a
        pending transfer is derived from its amount.
        """
        # One lock order for every money writer: the pair lock first, then the
        # transfer row. An accept and a withdraw arriving together would both
        # read ``requested`` and the later commit would overwrite the earlier
        # decision; with the pair lock they serialise with confirmations too.
        meta = await self.session.execute(
            select(
                Transfer.tenant_id, Transfer.from_member_id, Transfer.to_member_id
            ).where(Transfer.id == transfer_id)
        )
        pair = meta.one_or_none()
        if pair is not None:
            await lock_pair(self.session, pair[0], pair[1], pair[2])

        transfer = await load_locked_transfer(self.session, transfer_id)
        _assert_transfer_update_allowed(transfer, tenant_id)

        actor = await self.session.get(TenantMember, actor_member_id)
        self._assert_transfer_update_authorized(
            transfer, tenant_id, actor, actor_member_id, amount=amount, status=status
        )

        self._apply_transfer_changes(transfer, amount, description, status)

        await self.session.flush()

        await self._recalculate_transfer_participants(transfer)

        await log_activity(
            self.session,
            tenant_id,
            actor_member_id,
            "updated",
            "transfer",
            transfer.id,
            {"amount": transfer.amount, "status": transfer.status},
        )

        await self._clear_tenant_cache(tenant_id)

        return transfer

    def _apply_transfer_changes(
        self,
        transfer: Transfer,
        amount: int | None,
        description: str | None,
        status: str | None,
    ) -> None:
        """Apply the provided field changes to the transfer."""
        if amount is not None:
            self._apply_transfer_amount(transfer, amount)

        if description is not None:
            transfer.description = description

        if status is not None:
            self._apply_transfer_status(transfer, status)

        # `remaining_amount` is `amount - paid_amount`; a paid amount
        # above the total would make the remainder negative and
        # corrupt the member balances that sum it.
        if transfer.paid_amount > transfer.amount:
            raise ValueError(
                "Transfer amount cannot be lower than the amount already paid"
            )

    def _assert_transfer_update_authorized(
        self,
        transfer: Transfer,
        tenant_id: uuid.UUID,
        actor: TenantMember | None,
        actor_member_id: uuid.UUID,
        *,
        amount: int | None,
        status: str | None,
    ) -> None:
        """Ensure the actor may make these particular changes."""
        _assert_actor_in_tenant(tenant_id, actor)
        _assert_transfer_changes_allowed(
            transfer,
            actor,
            actor_member_id,
            amount=amount,
            status=status,
        )

    def _apply_transfer_amount(self, transfer: Transfer, amount: int) -> None:
        """Apply a new amount to the transfer."""
        _assert_valid_amount(amount)
        transfer.amount = amount
        # A completed transfer's paid amount tracks the amount; keep
        # them consistent so the balance does not go stale.
        if transfer.status == "completed":
            transfer.paid_amount = amount

    def _apply_transfer_status(self, transfer: Transfer, status: str) -> None:
        """Apply a new status to the transfer."""
        valid_statuses = {
            "pending",
            "progressing",
            "partially_paid",
            "completed",
            "rejected",
            "cancelled",
        }
        if status not in valid_statuses:
            raise ValueError(
                f"Invalid status: {status}. Must be one of {valid_statuses}"
            )
        transfer.status = status
        if status == "completed":
            transfer.paid_amount = transfer.amount
            transfer.completed_at = now_utc()
        elif transfer.completed_at is not None:
            # Moving a completed transfer back out of "completed" clears
            # the completion stamp — the money is no longer settled.
            transfer.completed_at = None

    async def delete(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        actor_member_id: uuid.UUID | None = None,
    ) -> bool:
        """
        Delete a transfer and reverse balance changes.

        Only manual (non-webhook settled) transfers can be deleted. Webhook-settled
        transfers are immutable sources of truth and must never be deleted.
        """
        transfer = await self.session.get(Transfer, transfer_id)
        if not transfer or transfer.tenant_id != tenant_id:
            return False

        # Webhook-settled or non-manual transfers are immutable sources of truth and cannot be deleted
        _assert_transfer_deletable(transfer)

        # Double check if any linked payment webhook exists to make absolutely sure
        if await self._payment_webhook_exists(transfer_id):
            raise ValueError("Cannot delete a transfer linked to a payment webhook")

        from_id = transfer.from_member_id
        to_id = transfer.to_member_id

        # Cancel any pending settlement batches linked to this transfer
        await self._cancel_linked_settlements(transfer_id)

        await self.session.delete(transfer)
        await self.session.flush()

        # Recalculate balances to reverse the transfer effect
        await self._recalculate_transfer_members(from_id, to_id)

        await log_activity(
            self.session,
            tenant_id,
            actor_member_id or to_id,
            "deleted",
            "transfer",
            transfer_id,
        )

        await self._clear_tenant_cache(tenant_id)

        return True

    async def _payment_webhook_exists(self, transfer_id: uuid.UUID) -> bool:
        """Whether a payment webhook is linked to this transfer."""
        from courtpay.models.payment import PaymentWebhook
        from sqlalchemy import select

        stmt = select(PaymentWebhook).where(
            PaymentWebhook.matched_transfer_id == transfer_id
        )
        result = await self.session.execute(stmt)
        webhook_exists = result.first()
        return bool(webhook_exists)

    async def _cancel_linked_settlements(self, transfer_id: uuid.UUID) -> None:
        """Cancel any pending settlement batches containing this transfer."""
        from courtpay.models.settlement import (
            SettlementBatch,
            settlement_batch_transfers,
        )

        # Find pending batches that contain this transfer
        stmt = (
            select(SettlementBatch)
            .join(
                settlement_batch_transfers,
                SettlementBatch.id == settlement_batch_transfers.c.settlement_batch_id,
            )
            .where(
                settlement_batch_transfers.c.transfer_id == transfer_id,
                SettlementBatch.status == "pending",
            )
        )
        result = await self.session.execute(stmt)
        affected_batches = list(result.scalars().all())

        for batch in affected_batches:
            batch.status = "cancelled"
            await log_activity(
                self.session,
                batch.tenant_id,
                batch.created_by,
                "auto_cancelled",
                "settlement_batch",
                batch.id,
                {"reason": "linked transfer deleted", "transfer_id": str(transfer_id)},
            )
        if affected_batches:
            await self.session.flush()

    async def _recalculate_transfer_members(
        self,
        from_member_id: uuid.UUID | None,
        to_member_id: uuid.UUID,
    ) -> None:
        """Recalculate balances of both sides of a transfer."""
        if from_member_id is not None:
            await recalculate(self.session, from_member_id)
        await recalculate(self.session, to_member_id)

    async def _recalculate_transfer_participants(self, transfer: Transfer) -> None:
        """Recalculate the balances of every member involved in a transfer."""
        for member_id in {transfer.from_member_id, transfer.to_member_id}:
            if member_id is not None:
                await recalculate(self.session, member_id)

    async def _recalculate_transfer_balances(
        self,
        from_id: uuid.UUID | None,
        to_id: uuid.UUID,
        status: str,
    ) -> None:
        """Recalculate the balances affected by a new transfer."""
        if status == "pending":
            if from_id is not None:
                await recalculate(self.session, from_id)
            await recalculate(self.session, to_id)

        if status == "completed":
            if from_id is not None:
                await recalculate(self.session, from_id)
            await recalculate(self.session, to_id)

    async def _clear_tenant_cache(self, tenant_id: uuid.UUID) -> None:
        """Invalidate the tenant's cached entries."""
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
