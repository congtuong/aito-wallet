import json
import logging
import time
from typing import Any, Protocol

import redis.asyncio as aioredis

from courtpay.config import settings

logger = logging.getLogger(__name__)


class CacheUnavailableError(RuntimeError):
    """Raised by a strict cache when the backend cannot be reached.

    A lenient cache turns a backend outage into a silent no-op, which is
    fine for a cache. It is not fine for a rate limiter: the control
    would disappear exactly when the system is under stress. Strict
    callers get this error instead and can fail closed.
    """


class CacheService(Protocol):
    """Abstract Protocol for all caching backends to achieve Dependency Inversion (DIP)."""

    async def get(self, key: str) -> Any | None:
        """Retrieve a deserialized value from the cache by its key."""
        ...

    async def set(self, key: str, value: Any, expire: int | None = None) -> None:
        """Store a serialized value into the cache with an optional TTL (in seconds)."""
        ...

    async def delete(self, key: str) -> None:
        """Remove a specific key from the cache."""
        ...

    async def clear_pattern(self, pattern: str) -> None:
        """Evict all keys matching a specific pattern (e.g. wildcard prefixes)."""
        ...


class InMemoryCacheService(CacheService):
    """Zero-dependency, thread-safe In-Memory cache for unit/integration testing."""

    def __init__(self):
        self._store: dict[str, str] = {}
        self._expires_at: dict[str, float] = {}

    async def get(self, key: str) -> Any | None:
        self._drop_if_expired(key)
        raw_val = self._store.get(key)
        if raw_val is None:
            return None
        try:
            return json.loads(raw_val)
        except json.JSONDecodeError:
            return raw_val

    async def set(self, key: str, value: Any, expire: int | None = None) -> None:
        self._store[key] = json.dumps(value)
        if expire is None:
            self._expires_at.pop(key, None)
        else:
            self._expires_at[key] = time.monotonic() + expire

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)
        self._expires_at.pop(key, None)

    async def clear_pattern(self, pattern: str) -> None:
        # Simplistic wildcard pattern matching for test cleanup
        clean_pattern = pattern.replace("*", "")
        keys_to_remove = [k for k in self._store.keys() if clean_pattern in k]
        for key in keys_to_remove:
            self._store.pop(key, None)
            self._expires_at.pop(key, None)

    def _drop_if_expired(self, key: str) -> None:
        deadline = self._expires_at.get(key)
        if deadline is not None and deadline <= time.monotonic():
            self._store.pop(key, None)
            self._expires_at.pop(key, None)


class RedisCacheService(CacheService):
    """Concrete cache backend leveraging high-performance asynchronous Redis.

    ``strict=True`` turns a backend outage into a
    :class:`CacheUnavailableError` instead of a silent no-op. Use it for
    the callers whose correctness depends on the cache being reachable —
    a rate limiter must not silently stop limiting.
    """

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        strict: bool = False,
    ):
        self.host = host or settings.REDIS_HOST
        self.port = port or settings.REDIS_PORT
        self.strict = strict
        self._client = None

    def _get_client(self) -> aioredis.Redis:
        if not self._client:
            timeout = settings.REDIS_SOCKET_TIMEOUT_SECONDS
            # A cache must fail fast. With no socket timeout a paused or
            # unreachable Redis holds the request — and the DB session it
            # already acquired — until the OS gives up, which drains the
            # connection pool and takes every endpoint down.
            self._client = aioredis.Redis(
                host=self.host,
                port=self.port,
                decode_responses=True,
                socket_connect_timeout=timeout,
                socket_timeout=timeout,
                retry_on_timeout=False,
                health_check_interval=30,
            )
        return self._client

    def _handle_error(self, operation: str, key: str, error: Exception) -> None:
        if self.strict:
            raise CacheUnavailableError(
                f"Redis {operation} failed for key '{key}': {error}"
            ) from error
        logger.warning(f"Redis {operation} error for key '{key}': {error}")

    async def get(self, key: str) -> Any | None:
        try:
            client = self._get_client()
            raw_val = await client.get(key)
            if raw_val is None:
                return None
            try:
                return json.loads(raw_val)
            except json.JSONDecodeError:
                return raw_val
        except Exception as e:
            self._handle_error("get", key, e)
            return None

    async def set(self, key: str, value: Any, expire: int | None = None) -> None:
        try:
            client = self._get_client()
            serialized = json.dumps(value)
            await client.set(key, serialized, ex=expire)
        except Exception as e:
            self._handle_error("set", key, e)

    async def delete(self, key: str) -> None:
        try:
            client = self._get_client()
            await client.delete(key)
        except Exception as e:
            self._handle_error("delete", key, e)

    async def clear_pattern(self, pattern: str) -> None:
        try:
            client = self._get_client()
            keys = await client.keys(pattern)
            if keys:
                await client.delete(*keys)
                logger.info(
                    f"Evicted {len(keys)} keys matching pattern '{pattern}' from Redis."
                )
        except Exception as e:
            logger.warning(f"Redis clear_pattern error for pattern '{pattern}': {e}")
