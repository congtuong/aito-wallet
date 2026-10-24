"""The strict cache fails closed when Redis is unreachable.

A lenient cache turns an outage into a silent no-op. That is fine for a
cache and wrong for a rate limiter: the control would disappear exactly
when the system is under stress.
"""

from __future__ import annotations

import pytest

from courtpay.services.cache.service import CacheUnavailableError, RedisCacheService


class _BrokenClient:
    """A Redis client whose every call fails."""

    async def get(self, key: str):
        raise ConnectionError("redis is down")

    async def set(self, key: str, value: str, ex: int | None = None):
        raise ConnectionError("redis is down")

    async def delete(self, key: str):
        raise ConnectionError("redis is down")


def _service(strict: bool) -> RedisCacheService:
    service = RedisCacheService(host="127.0.0.1", port=1, strict=strict)
    service._client = _BrokenClient()
    return service


@pytest.mark.asyncio
async def test_lenient_cache_swallows_the_outage():
    service = _service(strict=False)

    assert await service.get("k") is None
    await service.set("k", {"a": 1})
    await service.delete("k")


@pytest.mark.asyncio
async def test_strict_cache_raises_on_get():
    service = _service(strict=True)

    with pytest.raises(CacheUnavailableError):
        await service.get("k")


@pytest.mark.asyncio
async def test_strict_cache_raises_on_set():
    service = _service(strict=True)

    with pytest.raises(CacheUnavailableError):
        await service.set("k", {"a": 1})


@pytest.mark.asyncio
async def test_strict_cache_raises_on_delete():
    service = _service(strict=True)

    with pytest.raises(CacheUnavailableError):
        await service.delete("k")
