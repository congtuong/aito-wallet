"""The process-local limiter must not leak buckets.

Buckets are created per (action, key). An unauthenticated endpoint that takes
the key from the request body (forgot-password: one distinct email per call)
would otherwise grow the map forever — even while every response is 429.
"""

import time

import pytest

from courtpay.middleware.register_rate_limit import RateLimiter, limiter


def test_stale_buckets_are_swept_when_the_map_is_full(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(RateLimiter, "MAX_BUCKETS", 5)

    for index in range(5):
        assert limiter.check("probe", f"key-{index}", 1, 60) is True

    # Nothing is stale yet: a brand-new key is refused rather than allocated.
    assert limiter.check("probe", "key-5", 1, 60) is False
    assert len(limiter._buckets) == 5  # noqa: SLF001

    # Everything above is older than its window once time moves on.
    with limiter._lock:  # noqa: SLF001 - sweeping is what we are testing
        limiter._sweep(time.monotonic() + 61)  # noqa: SLF001
        assert len(limiter._buckets) == 0  # noqa: SLF001


def test_fresh_emails_cannot_grow_the_map_past_the_bound(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(RateLimiter, "MAX_BUCKETS", 3)

    for index in range(50):
        limiter.check("probe", f"email-{index}@example.com", 1, 60)

    assert len(limiter._buckets) <= 3  # noqa: SLF001 - the hard bound


@pytest.mark.asyncio
async def test_forgot_password_stops_allocating_buckets_after_the_ip_allowance(
    client, monkeypatch
):
    """Fresh addresses must not allocate a bucket once the IP is throttled."""
    from courtpay.routers.password import FORGOT_EMAIL_LIMIT, FORGOT_IP_LIMIT

    limiter.reset()

    for index in range(FORGOT_IP_LIMIT):
        response = await client.post(
            "/api/auth/forgot-password",
            json={"email": f"warm-{index}@example.com"},
        )
        assert response.status_code == 202, response.text

    buckets_before = len(limiter._buckets)  # noqa: SLF001

    for index in range(20):
        response = await client.post(
            "/api/auth/forgot-password",
            json={"email": f"fresh-{index}@example.com"},
        )
        assert response.status_code == 429

    # The IP bucket is the only new state; no per-email bucket was created.
    assert len(limiter._buckets) == buckets_before  # noqa: SLF001
    # 10 warm-up calls were allowed by the IP gate; each had its own email.
    assert buckets_before <= FORGOT_IP_LIMIT + 1
    assert FORGOT_EMAIL_LIMIT < FORGOT_IP_LIMIT
