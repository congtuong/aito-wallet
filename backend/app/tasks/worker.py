import uuid
import logging
from arq.connections import RedisSettings
from app.config import settings
from app.database import async_session
from app.services.transfers.service import TransferService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def send_debt_notification_job(
    ctx: dict,
    tenant_id: str,
    from_id: str,
    to_id: str,
    amount: int,
    desc: str | None,
    created_by: str | None,
) -> None:
    """ARQ Worker Job: Safely executes heavy notification queries and API delivery in isolation."""
    logger.info(f"ARQ Worker starting send_debt_notification_job for debtor {from_id}")
    try:
        async with async_session() as session:
            service = TransferService(session)
            await service._notify_debtor_batch_settlement(
                tenant_id=uuid.UUID(tenant_id),
                from_id=uuid.UUID(from_id),
                to_id=uuid.UUID(to_id),
                transfer_amount=amount,
                transfer_desc=desc,
                created_by=uuid.UUID(created_by) if created_by else None,
            )
            await session.commit()
        logger.info(
            f"ARQ Worker successfully finished send_debt_notification_job for debtor {from_id}"
        )
    except Exception as e:
        logger.error(
            f"ARQ Worker error running send_debt_notification_job: {e}", exc_info=True
        )
        raise e


class WorkerSettings:
    """Configuration class read by the ARQ CLI execution context."""

    functions = [send_debt_notification_job]
    redis_settings = RedisSettings(host=settings.REDIS_HOST, port=settings.REDIS_PORT)
