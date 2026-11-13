"""ARQ worker — notification outbox cron + verification email dispatch.

Two scheduling surfaces coexist on the same worker:

- **Crons** run periodically — ``process_notification_outbox`` (every
  5s), ``process_recurring_expenses`` (hourly), and
  ``run_cleanup_unverified_users`` (daily 01:00 UTC).
- **Functions** are enqueued by application code — currently only
  ``send_verification_email_job`` (called by
  ``VerificationService.send_code`` / ``resend_code``).
"""

import logging

from arq.connections import RedisSettings
from arq.cron import CronJob

from courtpay.config import settings
from courtpay.services.auth.cleanup import (
    run_cleanup_unverified_users,
    send_verification_email_job,
)
from courtpay.services.notifications.actions.store import cleanup_action_tokens
from courtpay.services.notifications.worker import process_notification_outbox
from courtpay.tasks.recurring_runner import process_recurring_expenses


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WorkerSettings:
    """Configuration class read by the ARQ CLI execution context."""

    functions = [send_verification_email_job]
    # Outbox drain — runs every 5 seconds, processes up to 100 rows per tick.
    cron_jobs = [
        CronJob(
            name="process_notification_outbox",
            coroutine=process_notification_outbox,
            month=None,
            day=None,
            weekday=None,
            hour=None,
            minute=None,
            second={0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55},
            microsecond=0,
            run_at_startup=False,
            unique=False,
            job_id=None,
            timeout_s=None,
            keep_result_s=None,
            keep_result_forever=False,
            max_tries=None,
        ),
        # Hourly execution of due recurring expenses. Weekly/monthly patterns
        # are advanced by RecurringService after each successful cash-out.
        CronJob(
            name="process_recurring_expenses",
            coroutine=process_recurring_expenses,
            month=None,
            day=None,
            weekday=None,
            hour=None,
            minute={0},
            second={0},
            microsecond=0,
            run_at_startup=False,
            unique=False,
            job_id=None,
            timeout_s=None,
            keep_result_s=None,
            keep_result_forever=False,
            max_tries=None,
        ),
        # Daily removal of action links that can no longer work.
        CronJob(
            name="cleanup_action_tokens",
            coroutine=cleanup_action_tokens,
            month=None,
            day=None,
            weekday=None,
            hour={2},
            minute={0},
            second={0},
            microsecond=0,
            run_at_startup=False,
            unique=False,
            job_id=None,
            timeout_s=None,
            keep_result_s=None,
            keep_result_forever=False,
            max_tries=None,
        ),
        # Daily hard-delete of unverified rows older than 24h. Verified
        # rows are never touched.
        CronJob(
            name="cleanup_unverified_users",
            coroutine=run_cleanup_unverified_users,
            month=None,
            day=None,
            weekday=None,
            hour={1},
            minute={0},
            second={0},
            microsecond=0,
            run_at_startup=False,
            unique=False,
            job_id=None,
            timeout_s=None,
            keep_result_s=None,
            keep_result_forever=False,
            max_tries=None,
        ),
    ]
    redis_settings = RedisSettings(host=settings.REDIS_HOST, port=settings.REDIS_PORT)
