"""In-memory sliding-window rate limiter for ghost-portal endpoints.

Different limits apply to different actions:
- verify: 10/hr per IP
- set-pin: 10/hr per IP
- change-pin: 5/hr per member_id

State is kept in process memory (a single dict). For multi-worker deploys,
swap the storage backend with Redis — the public API stays the same.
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


class GhostPortalLimiter:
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


limiter = GhostPortalLimiter()


# Per-action limits
VERIFY_LIMIT = 10
VERIFY_WINDOW = 3600
SET_PIN_LIMIT = 10
SET_PIN_WINDOW = 3600
CHANGE_PIN_LIMIT = 5
CHANGE_PIN_WINDOW = 3600
VOTE_LIMIT = 30
VOTE_WINDOW = 3600
JOIN_PHONE_MATCH_LIMIT = 10
JOIN_PHONE_MATCH_WINDOW = 3600
JOIN_PIN_VERIFY_LIMIT = 5
JOIN_PIN_VERIFY_WINDOW = 3600
JOIN_CLAIM_LIMIT = 5
JOIN_CLAIM_WINDOW = 3600
# `POST /api/auth/register` — bound bulk account creation that an attacker
# would otherwise use for phone/identity reconnaissance (the schema is silent
# on bad input, so the limiter is the throughput brake).
REGISTER_LIMIT = 5
REGISTER_WINDOW = 3600


def check_verify(client_ip: str) -> bool:
    return limiter.check("verify", client_ip, VERIFY_LIMIT, VERIFY_WINDOW)


def check_set_pin(client_ip: str) -> bool:
    return limiter.check("set_pin", client_ip, SET_PIN_LIMIT, SET_PIN_WINDOW)


def check_change_pin(member_id: str) -> bool:
    return limiter.check("change_pin", member_id, CHANGE_PIN_LIMIT, CHANGE_PIN_WINDOW)


def check_vote(client_ip: str) -> bool:
    return limiter.check("vote", client_ip, VOTE_LIMIT, VOTE_WINDOW)


def check_join_phone_match(client_ip: str) -> bool:
    return limiter.check(
        "join_phone_match",
        client_ip,
        JOIN_PHONE_MATCH_LIMIT,
        JOIN_PHONE_MATCH_WINDOW,
    )


def check_join_pin_verify(client_ip: str) -> bool:
    return limiter.check(
        "join_pin_verify",
        client_ip,
        JOIN_PIN_VERIFY_LIMIT,
        JOIN_PIN_VERIFY_WINDOW,
    )


def check_join_claim(member_id: str) -> bool:
    return limiter.check(
        "join_claim",
        member_id,
        JOIN_CLAIM_LIMIT,
        JOIN_CLAIM_WINDOW,
    )


def check_register(client_ip: str) -> bool:
    return limiter.check(
        "register",
        client_ip,
        REGISTER_LIMIT,
        REGISTER_WINDOW,
    )


def status_for(client_ip: str, member_id: str | None = None) -> dict:
    return {
        "verify_remaining": limiter.remaining(
            "verify", client_ip, VERIFY_LIMIT, VERIFY_WINDOW
        ),
        "set_pin_remaining": limiter.remaining(
            "set_pin", client_ip, SET_PIN_LIMIT, SET_PIN_WINDOW
        ),
        "change_pin_remaining": limiter.remaining(
            "change_pin",
            member_id if member_id is not None else client_ip,
            CHANGE_PIN_LIMIT,
            CHANGE_PIN_WINDOW,
        ),
    }
