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


def test_one_action_cannot_starve_another(monkeypatch):
    """Saturating one action must not consume every other action's ability to
    create a bucket."""
    limiter.reset()
    monkeypatch.setattr(RateLimiter, "MAX_BUCKETS_PER_ACTION", 2)

    assert limiter.check("send_code", "a@example.com", 5, 60) is True
    assert limiter.check("send_code", "b@example.com", 5, 60) is True
    # The action is at its share: a fresh key is refused…
    assert limiter.check("send_code", "c@example.com", 5, 60) is False
    # …but an unrelated action still gets its own bucket.
    assert limiter.check("login_ip", "203.0.113.7", 5, 60) is True


@pytest.mark.asyncio
async def test_saturated_signup_keys_do_not_block_login(client, monkeypatch):
    """Public signup keys are attacker-controlled; filling them must not 429 an
    unrelated login."""
    limiter.reset()
    monkeypatch.setattr(RateLimiter, "MAX_BUCKETS_PER_ACTION", 3)

    for index in range(5):
        await client.post(
            "/api/auth/register/send-code",
            json={"email": f"signup-{index}@example.com", "name": "Signup"},
        )

    blocked = await client.post(
        "/api/auth/register/send-code",
        json={"email": "signup-overflow@example.com", "name": "Signup"},
    )
    assert blocked.status_code == 429

    login = await client.post(
        "/api/auth/login",
        json={"email": "someone@example.com", "password": "wrong-password"},
    )
    assert login.status_code == 401, login.text


def test_send_code_ip_gate_short_circuits_before_the_email_bucket():
    """Route order is `not check_send_code_ip(...) or not check_send_code(...)`;
    an exhausted IP must never allocate a per-email bucket."""
    from courtpay.middleware.register_rate_limit import (
        SEND_CODE_IP_LIMIT,
        check_send_code,
        check_send_code_ip,
    )

    limiter.reset()
    ip = "198.51.100.5"
    for _ in range(SEND_CODE_IP_LIMIT):
        assert check_send_code_ip(ip) is True
    assert check_send_code_ip(ip) is False

    limited = (not check_send_code_ip(ip)) or (
        not check_send_code("fresh@example.com")
    )
    assert limited is True
    assert ("send_code", "fresh@example.com") not in limiter._buckets  # noqa: SLF001
