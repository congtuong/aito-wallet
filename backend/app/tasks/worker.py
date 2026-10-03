"""ARQ worker — only the notification outbox cron remains.

Phase 04 of the outbox rewrite. The legacy per-event worker jobs
(``send_notification_job``, ``send_bill_notification_job``,
``send_debt_notification_job``) are deleted — the outbox cron
(``process_notification_outbox``) handles all channel dispatch
uniformly.
"""

import logging

from arq.connections import RedisSettings
from arq.cron import CronJob

from app.config import settings
from app.services.notifications.worker import process_notification_outbox


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WorkerSettings:
    """Configuration class read by the ARQ CLI execution context."""

    functions = []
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
        )
    ]
    redis_settings = RedisSettings(host=settings.REDIS_HOST, port=settings.REDIS_PORT)
