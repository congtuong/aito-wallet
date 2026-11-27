"""The batches of a settlement.

Creating a batch of transfers, updating it, cancelling it and
completing it.
"""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from courtpay.models.settlement import SettlementBatch, settlement_batch_transfers
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.members.balance import recalculate
from courtpay.services.transfers.authorization import (
    assert_can_confirm_batch,
    assert_can_confirm_transfer,
)
from courtpay.services.transfers.locking import load_locked_transfer
from courtpay.shared.activity import log_activity
from courtpay.shared.idempotency import SETTLEMENT_CONFIRM, IdempotencyService
from courtpay.shared.locks import lock_pair
from courtpay.shared.roles import is_staff
from courtpay.shared.time import now_utc


def _settlement_confirmed_message(
    batch: SettlementBatch,
    paid_amount: int,
    completed_count: int,
) -> str:
    """Build the settlement-confirmed notification message."""
    if batch.to_member:
        return (
            f"{batch.to_member.name} đã xác nhận tất toán "
            f"{paid_amount:,} VND ({completed_count} khoản)"
        )
    return f"Tất toán {paid_amount:,} VND đã xác nhận ({completed_count} khoản)"


def _assert_actor_in_tenant(tenant_id: uuid.UUID, actor: TenantMember | None) -> None:
    """Ensure the actor exists in the tenant and is not archived."""
    if actor is None or actor.tenant_id != tenant_id:
        raise ValueError("Member not found")
    if actor.archived_at is not None:
        raise ValueError("Member is archived")


def _is_batch_cancellable_by(
    batch: SettlementBatch,
    actor: TenantMember,
    actor_member_id: uuid.UUID,
) -> bool:
    """Whether the actor is the debtor of the batch or an admin/owner."""
    is_debtor = batch.from_member_id == actor_member_id
    is_admin = is_staff(actor.role)
    return is_debtor or is_admin


def _open_transfers(transfers) -> list[Transfer]:
    """Filter transfers that are still pending/progressing/partially paid."""
    return [
        t for t in transfers if t.status in ("pending", "progressing", "partially_paid")
    ]


class SettlementBatchesMixin:
    """The batches of a settlement."""

    async def get_or_create_batch(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
        created_by: uuid.UUID,
        bank_config_id: uuid.UUID | None = None,
        *,
        notify: bool = True,
    ) -> SettlementBatch:
        """Get or create/update a pending settlement batch for a debt pair.

        Never cancels - always updates in place:
        - Existing batch: add new transfers, unlink completed ones, recalculate totals
        - No batch: create new
        - No debts: raise ValueError

        ``notify=False`` is for mechanical callers that need a FIFO container
        but not the creditor's "settlement created" request — a webhook that
        creates the batch is about to pay it, so asking the creditor to
        confirm receipt would be a request for a debt already settled.
        """
        # Snapshot current debts
        current_transfers = await self._get_pending_transfers(
            tenant_id, from_member_id, to_member_id
        )
        if not current_transfers:
            raise ValueError("No pending debts to settle")

        current_total = sum(t.remaining_amount for t in current_transfers)
        current_ids = {t.id for t in current_transfers}

        # Check for existing pending batch
        existing = await self._find_pending_batch(
            tenant_id, from_member_id, to_member_id
        )

        if existing is not None:
            # Update existing batch in place - never cancel
            return await self._update_existing_batch(existing, current_ids)

        # Create new batch with concurrent-create protection
        return await self._create_new_batch(
            tenant_id=tenant_id,
            from_member_id=from_member_id,
            to_member_id=to_member_id,
            created_by=created_by,
            bank_config_id=bank_config_id,
            current_transfers=current_transfers,
            current_total=current_total,
            notify=notify,
        )

    async def reconcile_pending_batch(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> SettlementBatch | None:
        """Re-point the pair's *existing* pending batch at the live transfers.

        Bookkeeping only: never creates a batch and never notifies. A batch
        left linking withdrawn transfers would make the next payment look like
        an overpayment (credit out of nothing) while the replacement debt
        stayed open, so callers that rebuild transfers must reconcile. The
        batch itself is only created when somebody actually asks to settle —
        that request is also the only moment the creditor is told.
        """
        existing = await self._find_pending_batch(
            tenant_id, from_member_id, to_member_id
        )
        if existing is None:
            return None
        current_transfers = await self._get_pending_transfers(
            tenant_id, from_member_id, to_member_id
        )
        current_ids = {t.id for t in current_transfers}
        return await self._update_existing_batch(existing, current_ids)

    async def _update_existing_batch(
        self,
        existing: SettlementBatch,
        current_ids: set[uuid.UUID],
    ) -> SettlementBatch:
        """Add newly-owed transfers to a pending batch and drop completed ones."""
        # Get current linked transfer IDs
        linked_ids = {t.id for t in existing.transfers}

        # Add new transfers (in snapshot but not linked)
        new_transfer_ids = current_ids - linked_ids
        await self._link_transfers(existing.id, new_transfer_ids)

        # Unlink completed transfers (linked but status is now "completed" from FIFO)
        # Filter to get only transfers that are still linked but have completed status
        completed_transfer_ids = [
            t.id for t in existing.transfers if t.status == "completed"
        ]
        await self._unlink_transfers(existing.id, completed_transfer_ids)

        # Re-sum remaining linked pending/partially_paid transfers
        await self.session.refresh(existing)
        remaining_transfers = _open_transfers(existing.transfers)
        existing.total_amount = sum(t.remaining_amount for t in remaining_transfers)
        existing.transfer_count = len(remaining_transfers)

        await self.session.flush()
        await self.session.refresh(existing)
        return existing

    async def _link_transfers(
        self, batch_id: uuid.UUID, transfer_ids: set[uuid.UUID]
    ) -> None:
        """Link transfers to a settlement batch."""
        for transfer_id in transfer_ids:
            await self.session.execute(
                settlement_batch_transfers.insert().values(
                    settlement_batch_id=batch_id, transfer_id=transfer_id
                )
            )

    async def _unlink_transfers(
        self, batch_id: uuid.UUID, transfer_ids: list[uuid.UUID]
    ) -> None:
        """Unlink transfers from a settlement batch."""
        for transfer_id in transfer_ids:
            await self.session.execute(
                settlement_batch_transfers.delete().where(
                    settlement_batch_transfers.c.settlement_batch_id == batch_id,
                    settlement_batch_transfers.c.transfer_id == transfer_id,
                )
            )

    async def _create_new_batch(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
        created_by: uuid.UUID,
        bank_config_id: uuid.UUID | None,
        current_transfers: list[Transfer],
        current_total: int,
        *,
        notify: bool = True,
    ) -> SettlementBatch:
        """Create a pending batch, link its transfers and notify the creditor."""
        if bank_config_id is not None:
            from courtpay.models.bank_config import BankConfig

            config = await self.session.get(BankConfig, bank_config_id)
            if config is None or config.tenant_id != tenant_id:
                raise ValueError("Bank configuration not found")

        batch = SettlementBatch(
            tenant_id=tenant_id,
            from_member_id=from_member_id,
            to_member_id=to_member_id,
            total_amount=current_total,
            transfer_count=len(current_transfers),
            status="pending",
            bank_config_id=bank_config_id,
            created_by=created_by,
        )
        try:
            # Only the savepoint is rolled back when the partial unique index
            # rejects this insert. A session-wide rollback would also discard
            # the caller's earlier writes — its idempotency claim and any
            # allocation already applied to another creditor — and then carry
            # on with a transaction that no longer contains them.
            async with self.session.begin_nested():
                self.session.add(batch)
                await self.session.flush()
        except IntegrityError:
            # Concurrent request won the partial unique index race
            winner = await self._find_pending_batch(
                tenant_id, from_member_id, to_member_id
            )
            if winner is not None:
                return winner
            raise

        # Link transfers
        for t in current_transfers:
            await self.session.execute(
                settlement_batch_transfers.insert().values(
                    settlement_batch_id=batch.id, transfer_id=t.id
                )
            )
        await self.session.flush()

        # Refresh to load relationship
        await self.session.refresh(batch)

        await log_activity(
            self.session,
            tenant_id,
            created_by,
            "created",
            "settlement",
            batch.id,
            {"amount": current_total, "transfers": len(current_transfers)},
        )

        # Notify creditor that a settlement was created — unless the caller
        # created it only to apply a payment it already holds.
        if notify:
            await self._notify_batch_created(batch, tenant_id, to_member_id)

        return batch

    async def _notify_batch_created(
        self,
        batch: SettlementBatch,
        tenant_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> None:
        """Notify the creditor that a settlement batch was created."""
        from courtpay.services.notifications.actions import (
            NotificationAction,
            NotificationMetadata,
        )

        actions = NotificationMetadata(
            actions=[
                NotificationAction(
                    id="confirm",
                    label="Xác nhận đã nhận tiền",
                    url=f"/api/tenants/{tenant_id}/settlements/{batch.id}/confirm",
                    method="POST",
                    variant="primary",
                )
            ]
        ).to_dict()
        await self._notify(
            tenant_id=tenant_id,
            member_id=to_member_id,
            type="settlement_created",
            title="Yêu cầu tất toán mới",
            message=(
                f"{batch.from_member.name} muốn tất toán "
                f"{batch.total_amount:,} VND ({batch.transfer_count} khoản)"
                if batch.from_member
                else f"Tất toán {batch.total_amount:,} VND ({batch.transfer_count} khoản)"
            ),
            metadata={
                "batch_id": str(batch.id),
                "amount": batch.total_amount,
                "transfer_count": batch.transfer_count,
                "from_name": getattr(batch.from_member, "name", None),
                **actions,
            },
        )

    async def cancel_batch(
        self,
        batch_id: uuid.UUID,
        tenant_id: uuid.UUID,
        actor_member_id: uuid.UUID,
    ) -> SettlementBatch:
        """Cancel a pending settlement batch.

        Only the debtor (the member who owes) or an admin/owner may
        cancel. Cancelling withdraws the settlement *request* — the
        underlying transfers keep their own status and remain visible as
        debts, so the money is still owed.

        A batch that is already paid or cancelled is not cancellable:
        cancelling a paid batch would undo a settled payment.
        """
        batch = await self.get_batch_for_tenant(batch_id, tenant_id)
        if batch is None:
            raise ValueError("Batch not found")

        actor = await self.session.get(TenantMember, actor_member_id)
        _assert_actor_in_tenant(tenant_id, actor)

        if not _is_batch_cancellable_by(batch, actor, actor_member_id):
            raise ValueError(
                "Access denied: only the debtor or an admin can cancel a settlement"
            )

        if batch.status != "pending":
            raise ValueError(f"Cannot cancel batch with status: {batch.status}")

        batch.status = "cancelled"
        from courtpay.services.notifications.actions.store import revoke_for_target

        await revoke_for_target(self.session, "settlement", batch.id)
        await self.session.flush()

        await log_activity(
            self.session,
            tenant_id,
            actor_member_id,
            "cancelled",
            "settlement",
            batch.id,
            {"total_amount": batch.total_amount},
        )
        return batch

    async def complete_batch(
        self,
        batch_id: uuid.UUID,
        paid_amount: int,
    ) -> SettlementBatch:
        """Complete a batch by marking all linked transfers as completed.

        Idempotent: if already paid, returns as-is.
        Supports overpayment (excess becomes a completed top-up credit to the payer)
        and underpayment (delegates to apply_payment for partial progress).
        """
        batch = await self.session.get(SettlementBatch, batch_id)
        if batch is None:
            raise ValueError("Batch not found")

        # Idempotent: already paid
        if batch.status == "paid":
            return batch

        if batch.status != "pending":
            raise ValueError(f"Cannot complete batch with status: {batch.status}")

        # Underpayment: treat as a partial payment application.
        if paid_amount < batch.total_amount:
            return await self.apply_payment(batch_id, paid_amount)

        now = now_utc()
        completed_count = self._complete_batch_transfers(batch, now)

        # Overpayment: create a completed top-up credit for the excess.
        overpayment = paid_amount - batch.total_amount
        self._create_batch_overpayment_credit(batch, overpayment, now)

        batch.status = "paid"
        batch.paid_at = now
        batch.paid_amount = paid_amount
        batch.total_amount = 0
        batch.transfer_count = 0
        await self.session.flush()

        # Recalculate balances for both members
        await recalculate(self.session, batch.from_member_id)
        await recalculate(self.session, batch.to_member_id)
        await self.session.flush()

        # Activity log
        await self._log_batch_completed(batch, completed_count, overpayment)

        # Notify debtor that settlement was confirmed
        await self._notify(
            tenant_id=batch.tenant_id,
            member_id=batch.from_member_id,
            type="settlement_confirmed",
            title="Tất toán đã xác nhận",
            message=_settlement_confirmed_message(batch, paid_amount, completed_count),
            metadata={"batch_id": str(batch.id)},
        )

        await self.session.refresh(batch)
        self.invalidate_summary_after_commit(batch.tenant_id)
        return batch

    async def _log_batch_completed(
        self,
        batch: SettlementBatch,
        completed_count: int,
        overpayment: int,
    ) -> None:
        """Record the batch completion in the activity log."""
        await log_activity(
            self.session,
            batch.tenant_id,
            batch.created_by,
            "completed",
            "settlement_batch",
            batch.id,
            {
                "total_amount": batch.total_amount,
                "transfer_count": batch.transfer_count,
                "completed_count": completed_count,
                "overpayment": overpayment if overpayment > 0 else 0,
            },
        )

    @staticmethod
    def _complete_batch_transfers(batch: SettlementBatch, now: datetime) -> int:
        """Mark the batch's eligible transfers as completed; return the count."""
        completed_count = 0
        for t in batch.transfers:
            if t.status == "completed":
                continue
            if t.status not in ("pending", "progressing", "partially_paid"):
                continue
            t.status = "completed"
            t.paid_amount = t.amount
            t.completed_at = now
            completed_count += 1
        return completed_count

    def _create_batch_overpayment_credit(
        self,
        batch: SettlementBatch,
        overpayment: int,
        now: datetime,
    ) -> None:
        """Overpayment: create a completed top-up credit for the excess."""
        if overpayment <= 0:
            return
        credit = Transfer(
            tenant_id=batch.tenant_id,
            from_member_id=None,
            to_member_id=batch.from_member_id,
            amount=overpayment,
            paid_amount=overpayment,
            description="Overpayment from settlement batch",
            created_by=batch.from_member_id,
            status="completed",
            settlement_method="manual",
            source="overpayment",
            completed_at=now,
        )
        self.session.add(credit)

    async def confirm_receipt(
        self,
        actor: TenantMember,
        *,
        transfer_id: uuid.UUID | None = None,
        batch_id: uuid.UUID | None = None,
        amount: int | None = None,
        notification_id: uuid.UUID | None = None,
        idempotency_key: str | None = None,
    ) -> SettlementBatch | Transfer:
        """Record money that arrived — exactly one scope, one authorisation rule.

        ``transfer_id`` confirms *that* transfer only (the notification names a
        single payment); ``batch_id`` pays the batch oldest-first. Neither path
        silently pays a different transfer, and an amount above what is
        outstanding is refused rather than clamped.

        ``idempotency_key`` belongs to the batch path: a partial confirm stays
        payable, so a retried request is indistinguishable from a second
        instalment of the same size without the client's key. The transfer
        path needs none — a completed transfer is already returned as-is.
        """
        if (transfer_id is None) == (batch_id is None):
            raise ValueError("Exactly one of transfer_id / batch_id is required")
        if transfer_id is not None:
            return await self._confirm_transfer_scope(
                actor, transfer_id, amount, notification_id
            )
        return await self._confirm_batch_scope(
            actor, batch_id, amount, notification_id, idempotency_key
        )

    async def _confirm_transfer_scope(
        self,
        actor: TenantMember,
        transfer_id: uuid.UUID,
        amount: int | None,
        notification_id: uuid.UUID | None = None,
    ) -> Transfer:
        pair = (
            await self.session.execute(
                select(
                    Transfer.tenant_id,
                    Transfer.from_member_id,
                    Transfer.to_member_id,
                ).where(Transfer.id == transfer_id)
            )
        ).one_or_none()
        if pair is None:
            raise ValueError("Payment not found")
        await lock_pair(self.session, pair[0], pair[1], pair[2])

        transfer = await load_locked_transfer(self.session, transfer_id)
        if transfer is None or transfer.tenant_id != actor.tenant_id:
            raise ValueError("Payment not found")
        assert actor.archived_at is None, "Member is archived"
        assert_can_confirm_transfer(transfer, actor, actor.id)
        from courtpay.services.notifications.actions.store import (
            guard_notification_action,
            revoke_for_target,
            settle_for_member,
        )

        if notification_id is not None:
            # An inbox card confirms once; the settlement page keeps working.
            await guard_notification_action(
                self.session,
                notification_id=notification_id,
                member_id=actor.id,
                target_type="transfer",
                target_id=transfer.id,
            )
        if transfer.status == "completed":
            # A repeated confirm is still a handled decision for the inbox.
            await settle_for_member(self.session, actor.id, "transfer", transfer.id)
            return transfer
        if transfer.status != "progressing":
            raise ValueError(f"Cannot approve transfer with status: {transfer.status}")

        remaining = transfer.amount - (transfer.paid_amount or 0)
        if amount is not None and amount > remaining:
            raise ValueError(f"Payment exceeds the remaining amount ({remaining})")
        transfer.status = "completed"
        transfer.paid_amount = transfer.amount
        transfer.verified_by = actor.id
        transfer.completed_at = now_utc()
        await self.session.flush()

        await log_activity(
            self.session,
            transfer.tenant_id,
            actor.id,
            "approved",
            "payment",
            transfer.id,
        )
        await self.reconcile_pending_batch(
            transfer.tenant_id, transfer.from_member_id, transfer.to_member_id
        )
        # Whichever entry point confirmed it, the inbox must show it handled.
        await settle_for_member(self.session, actor.id, "transfer", transfer.id)
        await revoke_for_target(self.session, "transfer", transfer.id)
        self.invalidate_summary_after_commit(transfer.tenant_id)
        return transfer

    async def _confirm_batch_scope(
        self,
        actor: TenantMember,
        batch_id: uuid.UUID,
        amount: int | None,
        notification_id: uuid.UUID | None = None,
        idempotency_key: str | None = None,
    ) -> SettlementBatch:
        # The batch is read without a lock only to learn its tenant: the
        # idempotency claim must be recorded before the state guard below,
        # or a replay of a confirm that finished the batch would be refused
        # instead of answered with the first request's result.
        batch = await self.session.get(SettlementBatch, batch_id)
        if batch is None:
            raise ValueError("Batch not found")
        if batch.tenant_id != actor.tenant_id:
            raise ValueError("Settlement not found")
        assert actor.archived_at is None, "Member is archived"
        # Authorise before answering a replay: the key is the client's, but
        # the permission to see this batch is still the server's to decide.
        assert_can_confirm_batch(batch, actor, actor.id)

        idempotency = IdempotencyService(self.session)
        claim = await idempotency.claim(
            tenant_id=batch.tenant_id,
            scope=SETTLEMENT_CONFIRM,
            key=idempotency_key,
            actor_member_id=actor.id,
            target_id=batch.id,
            amount=amount,
        )
        if claim is not None and claim.replayed:
            if claim.record.target_id != batch.id or claim.record.amount != amount:
                raise ValueError(
                    "Idempotency key was already used for a different request"
                )
            await self.session.refresh(batch)
            return batch

        batch = await self._get_pending_batch(batch_id)

        from courtpay.services.notifications.actions.store import (
            guard_notification_action,
        )

        if notification_id is not None:
            await guard_notification_action(
                self.session,
                notification_id=notification_id,
                member_id=actor.id,
                target_type="settlement",
                target_id=batch.id,
            )

        outstanding = sum(
            transfer.remaining_amount
            for transfer in batch.transfers
            if transfer.status in ("pending", "progressing", "partially_paid")
        )
        paid = outstanding if amount is None else amount
        if paid > outstanding:
            raise ValueError(f"Payment exceeds the outstanding amount ({outstanding})")

        updated = await self.apply_payment(batch_id, paid, caps_to_outstanding=True)
        await log_activity(
            self.session,
            batch.tenant_id,
            actor.id,
            "confirmed",
            "settlement",
            batch.id,
            {"amount": paid},
        )
        from courtpay.services.notifications.actions.store import (
            revoke_for_target,
            settle_for_member,
        )

        await settle_for_member(self.session, actor.id, "settlement", batch.id)
        if updated.status != "pending":
            await revoke_for_target(self.session, "settlement", batch.id)
        return updated

    async def _get_pending_batch(self, batch_id: uuid.UUID) -> SettlementBatch:
        """Fetch the batch to pay and ensure it is still pending.

        The row is locked for the rest of the transaction: two bank
        deliveries (or a delivery and a manual confirmation) arriving at
        once must not both read the same ``paid_amount`` and overwrite each
        other, which would lose a payment or duplicate the overpayment
        credit.
        """
        pair = (
            await self.session.execute(
                select(
                    SettlementBatch.tenant_id,
                    SettlementBatch.from_member_id,
                    SettlementBatch.to_member_id,
                ).where(SettlementBatch.id == batch_id)
            )
        ).one_or_none()
        if pair is None:
            raise ValueError("Batch not found")
        await lock_pair(self.session, pair[0], pair[1], pair[2])

        batch = (
            await self.session.execute(
                select(SettlementBatch)
                .where(SettlementBatch.id == batch_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if batch is None:
            raise ValueError("Batch not found")

        if batch.status != "pending":
            raise ValueError(
                f"Cannot apply payment to batch with status: {batch.status}"
            )
        return batch

    async def _find_pending_batch(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> SettlementBatch | None:
        """Find existing pending batch for a debt pair.

        Defensive: a partial unique index should guarantee at most one
        pending batch per (tenant, from, to) pair, but legacy data may
        contain duplicates. Pick the oldest (first-created) pending batch
        and silently cancel the rest so future queries stay clean.
        """
        stmt = (
            select(SettlementBatch)
            .where(
                SettlementBatch.tenant_id == tenant_id,
                SettlementBatch.from_member_id == from_member_id,
                SettlementBatch.to_member_id == to_member_id,
                SettlementBatch.status == "pending",
            )
            .order_by(SettlementBatch.created_at.asc())
        )
        result = await self.session.execute(stmt)
        batches = list(result.scalars().all())
        if not batches:
            return None

        keeper = batches[0]
        for stale in batches[1:]:
            stale.status = "cancelled"
        if len(batches) > 1:
            await self.session.flush()
        return keeper

    @staticmethod
    def _update_batch_totals(
        batch: SettlementBatch,
        remaining_linked: list[Transfer],
        now: datetime,
    ) -> None:
        """Mark the batch paid when nothing is left, else re-sum the remainder."""
        if not remaining_linked:
            batch.status = "paid"
            batch.paid_at = now
            batch.total_amount = 0
            batch.transfer_count = 0
        else:
            batch.total_amount = sum(t.remaining_amount for t in remaining_linked)
            batch.transfer_count = len(remaining_linked)

    async def _recalculate_batch_members(self, batch: SettlementBatch) -> None:
        """Recalculate the balances of both sides of the batch."""
        await recalculate(self.session, batch.from_member_id)
        await recalculate(self.session, batch.to_member_id)
        await self.session.flush()
