import asyncio
import logging

from app.database import async_session
from app.services.recurring.service import RecurringService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def run_recurring_task():
    """Main loop for the recurring expense runner."""
    logger.info("Starting Recurring Expense Runner...")

    while True:
        try:
            async with async_session() as session:
                service = RecurringService(session)
                success, failed = await service.run_all_due()

                if success > 0 or failed > 0:
                    logger.info(
                        f"Processed recurring expenses: {success} succeeded, {failed} failed"
                    )

                # Check every 1 hour (or less if needed)
                # For badminton groups, once per hour is plenty
                await asyncio.sleep(3600)

        except Exception as e:
            logger.error(f"Error in recurring task runner: {str(e)}")
            # Wait a bit before retrying on error
            await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(run_recurring_task())
