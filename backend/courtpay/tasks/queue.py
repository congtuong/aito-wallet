import logging
from typing import Any, Protocol

from arq import create_pool
from arq.connections import RedisSettings

from courtpay.config import settings

logger = logging.getLogger(__name__)


class TaskQueue(Protocol):
    """Abstract Protocol for Task Queues to isolate business services from broker libraries."""

    async def enqueue(self, job_name: str, *args: Any, **kwargs: Any) -> bool:
        """Enqueue a task; True when the broker accepted it."""
        ...


class ArqQueue(TaskQueue):
    """Concrete implementation of TaskQueue leveraging the ARQ library and Redis."""

    def __init__(self, host: str | None = None, port: int | None = None):
        self.host = host or settings.REDIS_HOST
        self.port = port or settings.REDIS_PORT
        self._pool = None

    async def enqueue(self, job_name: str, *args: Any, **kwargs: Any) -> bool:
        """Publish a background task to the Redis event broker.

        Returns True when the broker accepted the job. Callers that must
        report delivery (the verification email) read this; callers that are
        best-effort keep ignoring it. A broker failure is logged, never
        raised: it must not poison the caller's database transaction.
        """
        try:
            if not self._pool:
                self._pool = await create_pool(
                    RedisSettings(host=self.host, port=self.port)
                )

            await self._pool.enqueue_job(job_name, *args, **kwargs)
            logger.info(f"Successfully enqueued job '{job_name}' to ARQ.")
            return True
        except Exception as e:
            logger.error(
                f"Failed to enqueue job '{job_name}' to ARQ: {e}", exc_info=True
            )
            return False
