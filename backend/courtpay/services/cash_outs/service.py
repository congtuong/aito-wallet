from __future__ import annotations

import logging
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut
from courtpay.services.cache.service import CacheService
from courtpay.services.cash_outs.approvals import CashOutApprovalMixin
from courtpay.services.cash_outs.custom_split import CustomSplit
from courtpay.services.cash_outs.equal_split import EqualSplit
from courtpay.services.cash_outs.line_items import CashOutLineItemsMixin
from courtpay.services.cash_outs.percentage_split import PercentageSplit
from courtpay.services.cash_outs.protocols import SplitStrategy
from courtpay.services.cash_outs.shares import CashOutSharesMixin
from courtpay.services.cash_outs.transfers import CashOutTransfersMixin
from courtpay.services.cash_outs.validation import CashOutValidationMixin
from courtpay.shared.repository import SQLAlchemyRepository

from courtpay.tasks.queue import TaskQueue
from courtpay.services.cash_outs.lifecycle import CashOutLifecycleMixin
from courtpay.services.cash_outs.queries import CashOutQueriesMixin
from courtpay.services.cash_outs.updates import CashOutUpdatesMixin

logger = logging.getLogger(__name__)


class CashOutService(
    CashOutApprovalMixin,
    CashOutValidationMixin,
    CashOutLineItemsMixin,
    CashOutSharesMixin,
    CashOutTransfersMixin,
    CashOutLifecycleMixin,
    CashOutUpdatesMixin,
    CashOutQueriesMixin,
):
    """Service for managing cash outs."""

    _split_strategies: dict[str, SplitStrategy] = {
        "equal": EqualSplit(),
        "custom": CustomSplit(),
        "percentage": PercentageSplit(),
    }

    def __init__(
        self,
        session: AsyncSession,
        queue: TaskQueue | None = None,
        cache: CacheService | None = None,
    ):
        self.session = session
        self.queue = queue
        self.cache = cache
        self.repo = SQLAlchemyRepository(CashOut, session)

    async def _clear_tenant_cache(self, tenant_id) -> None:
        """Invalidate the tenant's cached entries (debts and summaries)."""
        if self.cache is not None:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
