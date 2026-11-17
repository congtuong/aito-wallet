"""Telling a debtor that a transfer was recorded."""

from __future__ import annotations

import uuid
from typing import Any
from courtpay.models.tenant_member import TenantMember
from courtpay.services.transfers.activity import log_activity


def _build_debt_notification_message(
    *,
    creditor_name: str,
    transfer_amount: int,
    transfer_desc: str | None,
    batch_total_amount: int,
) -> tuple[str, str]:
    """Build the title and body of the new-debt notification."""
    title = "Khoản nợ mới cần tất toán"
    desc_str = f"Nội dung: {transfer_desc}" if transfer_desc else "Không có nội dung"
    message = (
        f"Bạn có khoản nợ mới {transfer_amount:,} VND từ {creditor_name}. "
        f"{desc_str}. "
        f"Tổng dư nợ cần tất toán hiện tại: {batch_total_amount:,} VND."
    )
    return title, message


_BATCH_UNAVAILABLE = object()


class TransferNotificationsMixin:
    """Telling a debtor that a transfer was recorded."""

    async def _log_transfer_created(
        self,
        source: str,
        tenant_id: uuid.UUID,
        created_by: uuid.UUID | None,
        to_id: uuid.UUID,
        amount: int,
        description: str | None,
        transfer_id: uuid.UUID,
    ) -> None:
        """Log the creation of a manual transfer."""
        if source != "manual":
            return
        await log_activity(
            self.session,
            tenant_id,
            created_by or to_id,
            "created",
            "transfer",
            transfer_id,
            {"amount": amount, "description": description},
        )

    async def _maybe_notify_debtor(
        self,
        from_id: uuid.UUID | None,
        status: str,
        *,
        tenant_id: uuid.UUID,
        to_id: uuid.UUID,
        transfer_amount: int,
        transfer_desc: str | None,
        created_by: uuid.UUID | None,
    ) -> None:
        """Notify the debtor about a new pending/progressing transfer."""
        if from_id is None or status not in ("pending", "progressing"):
            return
        net_batch = await self._auto_net_pair(
            tenant_id=tenant_id,
            from_id=from_id,
            to_id=to_id,
            created_by=created_by,
        )
        if net_batch is not None:
            return
        # Outbox writes happen in this same TX; worker cron drains later.
        await self.notify_debtor_batch_settlement(
            tenant_id=tenant_id,
            from_id=from_id,
            to_id=to_id,
            transfer_amount=transfer_amount,
            transfer_desc=transfer_desc,
            created_by=created_by,
        )

    async def _auto_net_pair(
        self,
        *,
        tenant_id: uuid.UUID,
        from_id: uuid.UUID,
        to_id: uuid.UUID,
        created_by: uuid.UUID | None,
    ):
        """Net the pair when both directions now have outstanding debt."""
        from courtpay.services.settlements.port import auto_net_pair

        return await auto_net_pair(
            self.session,
            tenant_id=tenant_id,
            from_member_id=from_id,
            to_member_id=to_id,
            created_by=created_by or to_id,
        )

    async def refresh_settlement_batch(
        self,
        tenant_id: uuid.UUID,
        from_id: uuid.UUID,
        to_id: uuid.UUID,
        created_by: uuid.UUID | None = None,
        *,
        notify: bool = False,
    ) -> Any:
        """Re-point the debtor's pending batch at the transfers that now exist.

        Bookkeeping only. With ``notify=False`` it touches an *existing* batch
        and nothing else: no creation, no message. A batch still linking
        withdrawn transfers would make the next payment look like an
        overpayment, so callers that rebuild transfers must reconcile — but
        creating the batch is reserved for an actual settlement request.
        """
        if not notify:
            from courtpay.services.settlements.port import reconcile_pending_batch

            return await reconcile_pending_batch(
                self.session,
                tenant_id=tenant_id,
                from_member_id=from_id,
                to_member_id=to_id,
            )
        return await self._get_or_create_batch_safely(
            tenant_id=tenant_id,
            from_id=from_id,
            to_id=to_id,
            created_by=created_by,
        )

    async def notify_debtor_batch_settlement(
        self,
        tenant_id: uuid.UUID,
        from_id: uuid.UUID,
        to_id: uuid.UUID,
        transfer_amount: int,
        transfer_desc: str | None,
        created_by: uuid.UUID | None = None,
    ) -> None:
        """Group the transfer into a SettlementBatch and notify the debtor."""
        # Fetch debtor and creditor names
        debtor = await self.session.get(TenantMember, from_id)
        creditor = await self.session.get(TenantMember, to_id)
        if not debtor or not creditor:
            return

        batch = await self.refresh_settlement_batch(
            tenant_id=tenant_id,
            from_id=from_id,
            to_id=to_id,
            created_by=created_by,
            notify=True,
        )
        if batch is _BATCH_UNAVAILABLE:
            # If no pending debts found (should not happen as we just inserted one), skip
            return

        # Create the notification message
        title, message = _build_debt_notification_message(
            creditor_name=creditor.name,
            transfer_amount=transfer_amount,
            transfer_desc=transfer_desc,
            batch_total_amount=batch.total_amount,
        )

        # Outbox: write notification row in same TX; worker cron drains.
        from courtpay.services.notifications.outbox import NotificationOutbox

        await NotificationOutbox(self.session).enqueue(
            tenant_id=tenant_id,
            member_id=from_id,
            type="debt_transfer_created",
            title=title,
            message=message,
            notif_metadata={"batch_id": str(batch.id)},
            channels=("in_app", "telegram", "email"),
        )

    async def _get_or_create_batch_safely(
        self,
        *,
        tenant_id: uuid.UUID,
        from_id: uuid.UUID,
        to_id: uuid.UUID,
        created_by: uuid.UUID | None,
    ) -> Any:
        """Get or create the settlement batch, swallowing lookup failures."""
        from courtpay.services.settlements.port import get_or_create_batch

        try:
            return await get_or_create_batch(
                self.session,
                tenant_id=tenant_id,
                from_member_id=from_id,
                to_member_id=to_id,
                created_by=created_by or to_id,
            )
        except Exception:
            return _BATCH_UNAVAILABLE
