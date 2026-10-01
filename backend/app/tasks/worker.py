import uuid
import logging
from arq.connections import RedisSettings
from app.config import settings
from app.database import async_session
from app.services.notifications.email import EmailChannel
from app.services.notifications.telegram import TelegramChannel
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


async def send_notification_job(
    ctx: dict,
    channel_name: str,
    member_id: str,
    title: str,
    message: str,
    tenant_id: str,
    type: str,
    notif_metadata: dict | None = None,
) -> None:
    """ARQ worker job: executes one slow-channel notification (telegram or email).

    Re-opens a fresh DB session (workers are isolated from request lifecycle).
    Reconstructs the named channel and delegates to its send().
    Exceptions are re-raised so ARQ can retry the job.
    """
    logger.info(
        f"ARQ worker starting send_notification_job channel={channel_name} member={member_id}"
    )
    try:
        async with async_session() as session:
            if channel_name == "telegram":
                channel = TelegramChannel(session)
            elif channel_name == "email":
                channel = EmailChannel(session)
            else:
                logger.error(f"Unknown channel_name: {channel_name}")
                raise ValueError(f"Unknown channel_name: {channel_name}")

            await channel.send(
                member_id=uuid.UUID(member_id),
                title=title,
                message=message,
                tenant_id=uuid.UUID(tenant_id),
                type=type,
                notif_metadata=notif_metadata,
            )
            await session.commit()
        logger.info(f"ARQ worker finished send_notification_job channel={channel_name}")
    except Exception as exc:
        logger.error(f"ARQ worker error in send_notification_job: {exc}", exc_info=True)
        raise


async def send_bill_notification_job(
    ctx: dict,
    tenant_id: str,
    cash_out_id: str,
    event: str,
) -> None:
    """ARQ worker job: dispatch cash-out bill notifications (in-app inline).

    Re-opens a fresh session and delegates to CashOutService.dispatch_bill_notifications.
    The service uses build_inline_only so slow channels are NOT re-enqueued —
    workers are already async, no recursion.
    """
    logger.info(
        f"ARQ worker starting send_bill_notification_job cash_out={cash_out_id} event={event}"
    )
    try:
        async with async_session() as session:
            from app.services.cash_outs.service import CashOutService

            service = CashOutService(session)
            await service.dispatch_bill_notifications(
                tenant_id=uuid.UUID(tenant_id),
                cash_out_id=uuid.UUID(cash_out_id),
                event=event,
            )
            await session.commit()
        logger.info("ARQ worker finished send_bill_notification_job")
    except Exception as exc:
        logger.error(
            f"ARQ worker error in send_bill_notification_job: {exc}", exc_info=True
        )
        raise


class WorkerSettings:
    """Configuration class read by the ARQ CLI execution context."""

    functions = [
        send_debt_notification_job,
        send_notification_job,
        send_bill_notification_job,
    ]
    redis_settings = RedisSettings(host=settings.REDIS_HOST, port=settings.REDIS_PORT)
