"""Process-local rate limiter.

Sliding-window limiter exposed only to the registration endpoint.
New surfaces should reuse ``limiter`` directly with their own (action,
limit, window) tuple, or move to Redis when a single process can no
longer absorb the load.
"""

from __future__ import annotations

import time
from collections import deque
from threading import Lock
from typing import Deque


class _Bucket:
    __slots__ = ("events", "window")

    def __init__(self, window_seconds: int) -> None:
        self.window = window_seconds
        self.events: Deque[float] = deque()


class RateLimiter:
    """Sliding-window limiter keyed by (action, key). Process-local."""

    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str], _Bucket] = {}
        self._lock = Lock()

    def reset(self) -> None:
        """Wipe all state — intended for tests only."""
        with self._lock:
            self._buckets.clear()

    def remaining(self, action: str, key: str, limit: int, window_seconds: int) -> int:
        """Return the number of remaining calls for (action, key)."""
        with self._lock:
            self._evict(action, key, window_seconds)
            bucket = self._buckets[(action, key)]
            return max(0, limit - len(bucket.events))

    def check(self, action: str, key: str, limit: int, window_seconds: int) -> bool:
        """Return True if the call is allowed (and record it); False if rate-limited."""
        with self._lock:
            self._evict(action, key, window_seconds)
            bucket = self._buckets[(action, key)]
            if len(bucket.events) >= limit:
                return False
            bucket.events.append(time.monotonic())
            return True

    def _evict(self, action: str, key: str, window_seconds: int) -> None:
        bucket = self._buckets.get((action, key))
        if bucket is None:
            self._buckets[(action, key)] = _Bucket(window_seconds)
            return
        cutoff = time.monotonic() - window_seconds
        while bucket.events and bucket.events[0] < cutoff:
            bucket.events.popleft()


limiter = RateLimiter()


# `POST /api/auth/register` — bound bulk account creation that an attacker
# would otherwise use for phone/identity reconnaissance (the schema is silent
# on bad input, so the limiter is the throughput brake).
REGISTER_LIMIT = 5
REGISTER_WINDOW = 3600


def check_register(client_ip: str) -> bool:
    return limiter.check(
        "register",
        client_ip,
        REGISTER_LIMIT,
        REGISTER_WINDOW,
    )
