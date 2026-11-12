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
    """Sliding-window limiter keyed by (action, key). Process-local.

    Buckets are created lazily per key, so a caller that supplies a fresh key
    on every request (one distinct email per forgot-password call, say) would
    otherwise grow the map forever. ``MAX_BUCKETS`` bounds it: when the map is
    full, buckets with no live events are dropped before a new one is created.
    """

    #: Roughly 10k live buckets is far more than any real tenant produces inside
    #: one window; the sweep keeps an attacker from turning this into a leak.
    MAX_BUCKETS = 10_000

    #: One action cannot consume the whole map. A public endpoint that keys on
    #: caller-supplied values (one fresh email per request) is bounded on its
    #: own, so saturating it never starves login or password reset.
    MAX_BUCKETS_PER_ACTION = 2_000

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
            now = time.monotonic()
            if (action, key) not in self._buckets:
                if self._action_bucket_count(action) >= self.MAX_BUCKETS_PER_ACTION:
                    self._sweep(now)
                    if (
                        self._action_bucket_count(action)
                        >= self.MAX_BUCKETS_PER_ACTION
                    ):
                        # This action has spent its share of the map: refuse the
                        # new key instead of starving every other action.
                        return False
                if len(self._buckets) >= self.MAX_BUCKETS:
                    self._sweep(now)
                    if len(self._buckets) >= self.MAX_BUCKETS:
                        return False
            self._evict(action, key, window_seconds, now)
            bucket = self._buckets[(action, key)]
            if len(bucket.events) >= limit:
                return False
            bucket.events.append(now)
            return True

    def _action_bucket_count(self, action: str) -> int:
        """How many live keys one action currently holds."""
        return sum(1 for bucket_action, _ in self._buckets if bucket_action == action)

    def _sweep(self, now: float) -> None:
        """Drop buckets that hold no live events (called only when full)."""
        for bucket_key, bucket in list(self._buckets.items()):
            if not bucket.events or bucket.events[-1] <= now - bucket.window:
                del self._buckets[bucket_key]

    def _evict(
        self, action: str, key: str, window_seconds: int, now: float
    ) -> None:
        bucket = self._buckets.get((action, key))
        if bucket is None:
            self._buckets[(action, key)] = _Bucket(window_seconds)
            return
        cutoff = now - window_seconds
        while bucket.events and bucket.events[0] < cutoff:
            bucket.events.popleft()


limiter = RateLimiter()


#: Per-IP ceilings for the public code endpoints. The per-email buckets already
#: bound one address; these stop an attacker rotating addresses from growing the
#: map one email at a time.
SEND_CODE_IP_LIMIT = 20
RESEND_CODE_IP_LIMIT = 30
CODE_IP_WINDOW = 3600


def check_send_code_ip(ip: str) -> bool:
    return limiter.check("send_code_ip", ip, SEND_CODE_IP_LIMIT, CODE_IP_WINDOW)


def check_resend_code_ip(ip: str) -> bool:
    return limiter.check("resend_code_ip", ip, RESEND_CODE_IP_LIMIT, CODE_IP_WINDOW)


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
