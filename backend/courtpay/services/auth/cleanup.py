"""ARQ cron entry points for the auth-verification subsystem.

- ``send_verification_email_job`` — fires the actual SMTP send for a
  freshly-issued 6-digit code. Runs in the same ARQ pool as
  ``process_notification_outbox`` so retries / dead-letter are uniform.
- ``run_cleanup_unverified_users`` — daily cron that hard-deletes
  unverified user rows older than the retention window.
"""

from __future__ import annotations

import logging

from courtpay.config import settings
from courtpay.database import async_session
from courtpay.services.auth.email_sender import VerificationCodeEmailSender

logger = logging.getLogger(__name__)


async def send_verification_email_job(
    ctx: dict,
    *,
    to_email: str,
    name: str,
    code: str,
) -> None:
    """ARQ function. Build the verification message + send via SMTP.

    Lives outside the request handler so a transient SMTP outage doesn't
    delay the response or roll back the user-row write that issued the
    code.
    """
    if settings.EMAIL_LOG_CODES:
        from courtpay.services.auth.verification_codes import CODE_LOG_MARKER

        logger.info("%s email=%s code=%s", CODE_LOG_MARKER, to_email, code)
    sender = VerificationCodeEmailSender()
    await sender.send_to(
        to_email=to_email,
        name=name,
        code=code,
        ttl_minutes=15,
    )


async def run_cleanup_unverified_users(ctx: dict) -> None:
    """ARQ cron — daily 01:00 UTC. Hard-delete unverified rows older
    than 24h. Reuses the existing ARQ infra already wired into
    ``WorkerSettings``."""
    from courtpay.services.auth.verification_service import VerificationService

    async with async_session() as session:
        service = VerificationService(session)
        deleted = await service.cleanup_unverified_users(retention_hours=24)
        await session.commit()
        if deleted:
            logger.info("cleanup_unverified_users deleted %d rows", deleted)
