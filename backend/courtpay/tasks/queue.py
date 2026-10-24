import logging
from typing import Any, Protocol

from arq import create_pool
from arq.connections import RedisSettings

from courtpay.config import settings

logger = logging.getLogger(__name__)


class TaskQueue(Protocol):
    """Abstract Protocol for Task Queues to isolate business services from broker libraries."""

    async def enqueue(self, job_name: str, *args: Any, **kwargs: Any) -> None:
        """Enqueue a task to be processed asynchronously by a worker."""
        ...


class ArqQueue(TaskQueue):
    """Concrete implementation of TaskQueue leveraging the ARQ library and Redis."""

    def __init__(self, host: str | None = None, port: int | None = None):
        self.host = host or settings.REDIS_HOST
        self.port = port or settings.REDIS_PORT
        self._pool = None

    async def enqueue(self, job_name: str, *args: Any, **kwargs: Any) -> None:
        """Publishes a background task to the Redis event broker."""
        try:
            if not self._pool:
                self._pool = await create_pool(
                    RedisSettings(host=self.host, port=self.port)
                )

            await self._pool.enqueue_job(job_name, *args, **kwargs)
            logger.info(f"Successfully enqueued job '{job_name}' to ARQ.")
        except Exception as e:
            logger.error(
                f"Failed to enqueue job '{job_name}' to ARQ: {e}", exc_info=True
            )
            # Fail silently to avoid breaking the user's primary database transactions on broker crash
