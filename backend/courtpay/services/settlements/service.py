"""Settlement service - batch debt settlement between members.

Provides idempotent batch creation, webhook/manual completion, and cancellation.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.services.cache.service import CacheService
from courtpay.tasks.queue import TaskQueue
from courtpay.services.settlements.bank import SettlementBankMixin
from courtpay.services.settlements.batches import SettlementBatchesMixin
from courtpay.services.settlements.fifo import SettlementFifoMixin
from courtpay.services.settlements.net_settlement import SettlementNetMixin
from courtpay.services.settlements.payment_requests import (
    SettlementPaymentRequestsMixin,
)
from courtpay.services.settlements.queries import SettlementQueriesMixin


class SettlementService(
    SettlementBatchesMixin,
    SettlementFifoMixin,
    SettlementNetMixin,
    SettlementBankMixin,
    SettlementQueriesMixin,
    SettlementPaymentRequestsMixin,
):
    """Service for managing batch debt settlements."""

    def __init__(
        self,
        session: AsyncSession,
        queue: TaskQueue | None = None,
        cache: CacheService | None = None,
    ):
        self.session = session
        self.queue = queue
        self.cache = cache

    def invalidate_summary_after_commit(self, tenant_id: uuid.UUID) -> None:
        """Evict the tenant's cached debt summary once the transaction commits.

        The cached summary is tenant-scoped (``tenant:<id>:member:<id>:summary``
        and the tenant-wide variant). Evicting before the commit lets a
        concurrent reader repopulate the key with the pre-commit value, so the
        eviction is queued on ``get_db``'s post-commit hook instead.
        """
        if self.cache is None:
            return
        cache = self.cache
        pattern = f"tenant:{tenant_id}:*"

        async def _evict() -> None:
            await cache.clear_pattern(pattern)

        self.session.info.setdefault("post_commit_tasks", []).append(_evict)
