import json
import logging
from typing import Any, Protocol

import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)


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

    async def get(self, key: str) -> Any | None:
        raw_val = self._store.get(key)
        if raw_val is None:
            return None
        try:
            return json.loads(raw_val)
        except json.JSONDecodeError:
            return raw_val

    async def set(self, key: str, value: Any, expire: int | None = None) -> None:
        self._store[key] = json.dumps(value)

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)

    async def clear_pattern(self, pattern: str) -> None:
        # Simplistic wildcard pattern matching for test cleanup
        clean_pattern = pattern.replace("*", "")
        keys_to_remove = [k for k in self._store.keys() if clean_pattern in k]
        for key in keys_to_remove:
            self._store.pop(key, None)


class RedisCacheService(CacheService):
    """Concrete cache backend leveraging high-performance asynchronous Redis."""

    def __init__(self, host: str | None = None, port: int | None = None):
        self.host = host or settings.REDIS_HOST
        self.port = port or settings.REDIS_PORT
        self._client = None

    def _get_client(self) -> aioredis.Redis:
        if not self._client:
            self._client = aioredis.Redis(
                host=self.host,
                port=self.port,
                decode_responses=True,
            )
        return self._client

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
            logger.warning(f"Redis get error for key '{key}': {e}")
            return None

    async def set(self, key: str, value: Any, expire: int | None = None) -> None:
        try:
            client = self._get_client()
            serialized = json.dumps(value)
            await client.set(key, serialized, ex=expire)
        except Exception as e:
            logger.warning(f"Redis set error for key '{key}': {e}")

    async def delete(self, key: str) -> None:
        try:
            client = self._get_client()
            await client.delete(key)
        except Exception as e:
            logger.warning(f"Redis delete error for key '{key}': {e}")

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
