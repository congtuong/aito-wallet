from __future__ import annotations
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.transfer import Transfer
from courtpay.shared.time import now_utc
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.activity import log_activity
from courtpay.tasks.queue import TaskQueue
from courtpay.services.cache.service import CacheService
from courtpay.services.transfers.validation import (
    _assert_members_in_tenant,
    _assert_transfer_completable,
    _assert_valid_amount,
    _assert_valid_transfer_participants,
    _assert_valid_transfer_status,
)
from courtpay.services.transfers.notifications import TransferNotificationsMixin
from courtpay.services.transfers.summary import TransferSummaryMixin
from courtpay.services.transfers.updates import TransferUpdatesMixin

# Re-exported: the balance recalculation is called from the updates
# mixin, but the test suite patches it on this module.
from courtpay.services.members.balance import recalculate  # noqa: F401


def _build_transfer_record(
    *,
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID | None,
    from_id: uuid.UUID | None,
    to_id: uuid.UUID,
    amount: int,
    description: str | None,
    created_by: uuid.UUID | None,
    status: str,
    settlement_method: str,
    source: str,
    settled_by_webhook_id: uuid.UUID | None,
    split_id: uuid.UUID | None,
) -> Transfer:
    """Build the Transfer row for a new transfer."""
    completed_at = now_utc() if status == "completed" else None
    return Transfer(
        tenant_id=tenant_id,
        cash_out_id=cash_out_id,
        from_member_id=from_id,
        to_member_id=to_id,
        amount=amount,
        paid_amount=amount if status == "completed" else 0,
        description=description,
        created_by=created_by or from_id,
        status=status,
        settlement_method=settlement_method,
        source=source,
        completed_at=completed_at,
        settled_by_webhook_id=settled_by_webhook_id,
        split_id=split_id,
    )


class TransferService(
    TransferSummaryMixin,
    TransferNotificationsMixin,
    TransferUpdatesMixin,
):
    """Service for managing money transfers between members."""

    def __init__(
        self,
        session: AsyncSession,
        queue: TaskQueue | None = None,
        cache: CacheService | None = None,
    ):
        self.session = session
        self.repo = SQLAlchemyRepository(Transfer, session)
        self.queue = queue
        self.cache = cache

    async def create(
        self,
        tenant_id: uuid.UUID,
        cash_out_id: uuid.UUID | None,
        from_id: uuid.UUID | None,
        to_id: uuid.UUID,
        amount: int,
        description: str | None = None,
        created_by: uuid.UUID | None = None,
        status: str = "completed",
        settlement_method: str = "manual",
        source: str = "manual",
        settled_by_webhook_id: uuid.UUID | None = None,
        split_id: uuid.UUID | None = None,
        recalculate_balances: bool = True,
        log_creation: bool = True,
        notify_debtor: bool = True,
    ) -> Transfer:
        """
        Create a new transfer between members.

        Updates both members' balances to reflect the transfer.
        - Sender gets credit (+amount) for sending money
        - Receiver gets debit (-amount) for receiving money

        When from_id is None, this is a topup transfer (no sender).

        Args:
            tenant_id: Tenant UUID
            from_id: Sender member UUID (None for topups)
            to_id: Receiver member UUID
            amount: Amount to transfer
            description: Optional description
            created_by: Member UUID who created the transfer (required when from_id is None)

        Returns:
            Created Transfer instance

        Raises:
            ValueError: If from_id == to_id (cannot transfer to oneself)
            ValueError: If from_id is None and created_by is None
            ValueError: If the amount is not positive
            ValueError: If a party is not a live member of ``tenant_id``
        """
        _assert_valid_amount(amount)
        self._validate_transfer_creation(from_id, to_id, created_by, status)
        # Only the parties move balances; ``created_by`` is audit metadata and
        # is not required to be a member row (webhook/system flows).
        parties = [to_id] + ([from_id] if from_id is not None else [])
        await _assert_members_in_tenant(self.session, tenant_id, parties)

        transfer = _build_transfer_record(
            tenant_id=tenant_id,
            cash_out_id=cash_out_id,
            from_id=from_id,
            to_id=to_id,
            amount=amount,
            description=description,
            created_by=created_by,
            status=status,
            settlement_method=settlement_method,
            source=source,
            settled_by_webhook_id=settled_by_webhook_id,
            split_id=split_id,
        )
        self.session.add(transfer)
        await self.session.flush()

        if recalculate_balances:
            await self._recalculate_transfer_balances(from_id, to_id, status)

        # Manual creations are audited here. Transfers the cash-out flow
        # generates pass ``log_creation=False``: their actor is the member who
        # closed the expense, which the cash-out's own activity row records —
        # logging them here would credit the expense creator instead.
        if log_creation:
            await self._log_transfer_created(
                source, tenant_id, created_by, to_id, amount, description, transfer.id
            )

        if notify_debtor:
            await self._maybe_notify_debtor(
                from_id,
                status,
                tenant_id=tenant_id,
                to_id=to_id,
                transfer_amount=amount,
                transfer_desc=description,
                created_by=created_by,
            )

        await self._clear_tenant_cache(tenant_id)

        return transfer

    def _validate_transfer_creation(
        self,
        from_id: uuid.UUID | None,
        to_id: uuid.UUID,
        created_by: uuid.UUID | None,
        status: str,
    ) -> None:
        """Validate the transfer's participants, creator and status."""
        _assert_valid_transfer_participants(from_id, to_id, created_by)
        _assert_valid_transfer_status(status)

    async def complete(
        self,
        transfer_id: uuid.UUID,
        *,
        settled_by_webhook_id: uuid.UUID | None = None,
        recalculate_balances: bool = True,
    ) -> Transfer:
        transfer = await self.session.get(Transfer, transfer_id)
        if not transfer:
            raise ValueError("Transfer not found")
        if transfer.status == "completed":
            return transfer
        _assert_transfer_completable(transfer)

        transfer.status = "completed"
        transfer.paid_amount = transfer.amount
        transfer.completed_at = now_utc()
        transfer.settled_by_webhook_id = settled_by_webhook_id
        await self.session.flush()

        if recalculate_balances:
            await self._recalculate_transfer_members(
                transfer.from_member_id, transfer.to_member_id
            )

        await log_activity(
            self.session,
            transfer.tenant_id,
            transfer.to_member_id,  # Receiver typically completes
            "completed",
            "transfer",
            transfer.id,
        )

        await self._clear_tenant_cache(transfer.tenant_id)

        return transfer
