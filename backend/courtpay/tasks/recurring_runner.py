"""ARQ cron entry point for recurring expenses."""

import logging

from courtpay.database import async_session
from courtpay.services.recurring.service import RecurringService

logger = logging.getLogger(__name__)


async def process_recurring_expenses(ctx: dict | None = None) -> None:
    """Run one batch of due recurring expenses.

    Registered as an hourly cron in ``courtpay.tasks.worker.WorkerSettings``.
    ``RecurringService.run_all_due`` executes each due item in its own
    savepoint, so a failing item persists nothing and is retried next cycle.
    """
    async with async_session() as session:
        service = RecurringService(session)
        success, failed = await service.run_all_due()

    if success > 0 or failed > 0:
        logger.info(
            "Processed recurring expenses: %s succeeded, %s failed",
            success,
            failed,
        )
