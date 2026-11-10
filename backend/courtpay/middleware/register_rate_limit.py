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

from courtpay.utils.email import normalize_email


class _Bucket:
    __slots__ = ("events", "window")

    def __init__(self, window_seconds: int) -> None:
        self.window = window_seconds
        self.events: deque[float] = deque()


class RateLimiter:
    """Sliding-window limiter keyed by (action, key). Process-local."""

    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str], _Bucket] = {}
        self._lock = Lock()

    def reset(self) -> None:
        """Wipe all state — intended for tests only."""
        with self._lock:
            self._buckets.clear()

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


# `POST /api/auth/register/send-code` — bound verification-code issuance
# per email. 5/hr caps attacker enumeration before rate-limit kicks in,
# and matches the pre-email-verification 5/hr register bucket.
SEND_LIMIT = 5
SEND_WINDOW = 3600


def check_send_code(email: str) -> bool:
    # The bucket key is the canonical address: a case variant must not buy
    # a fresh allowance.
    return limiter.check(
        "send_code",
        normalize_email(email) or email,
        SEND_LIMIT,
        SEND_WINDOW,
    )


# `POST /api/auth/register/resend-code` — independent bucket so a user
# who's already in the 5/hr send window can still get a fresh code.
# 1/min is the only legal cadence for legitimate retries.
RESEND_LIMIT = 1
RESEND_WINDOW = 60


def check_resend_code(email: str) -> bool:
    return limiter.check(
        "resend_code",
        normalize_email(email) or email,
        RESEND_LIMIT,
        RESEND_WINDOW,
    )
