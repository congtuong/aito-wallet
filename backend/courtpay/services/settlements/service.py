"""Settlement service - batch debt settlement between members.

Provides idempotent batch creation, webhook/manual completion, and cancellation.
"""

from __future__ import annotations


from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.tasks.queue import TaskQueue
from courtpay.services.settlements.bank import SettlementBankMixin
from courtpay.services.settlements.batches import SettlementBatchesMixin
from courtpay.services.settlements.fifo import SettlementFifoMixin
from courtpay.services.settlements.net_settlement import SettlementNetMixin
from courtpay.services.settlements.queries import SettlementQueriesMixin


class SettlementService(
    SettlementBatchesMixin,
    SettlementFifoMixin,
    SettlementNetMixin,
    SettlementBankMixin,
    SettlementQueriesMixin,
):
    """Service for managing batch debt settlements."""

    def __init__(self, session: AsyncSession, queue: TaskQueue | None = None):
        self.session = session
        self.queue = queue
