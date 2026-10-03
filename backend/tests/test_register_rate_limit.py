"""``POST /api/auth/register`` is rate-limited per IP.

The schema-level phone validation is silent on bad input, so the limiter
is the throughput brake that prevents an attacker from iterating through
the phone/identity space by repeatedly calling register.
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.middleware.register_rate_limit import REGISTER_LIMIT


@pytest.mark.asyncio
class TestRegisterRateLimit:
    async def test_register_blocks_after_threshold(self, async_client: AsyncClient):
        # ``REGISTER_LIMIT`` distinct emails — each creates a fresh user but
        # the limiter still counts the request.
        last_status = None
        for i in range(REGISTER_LIMIT + 2):
            r = await async_client.post(
                "/api/auth/register",
                json={
                    "email": f"user{i}@example.com",
                    "password": "password123",
                    "name": f"User {i}",
                },
            )
            last_status = r.status_code
            if r.status_code == 429:
                break
        assert last_status == 429
        body = r.json()
        assert "Too many registration attempts" in body["detail"]

    async def test_register_includes_phone_in_rate_counted_request(
        self, async_client: AsyncClient
    ):
        """Even an invalid phone (silently collapsed) still consumes the budget."""
        # Fill the bucket to its limit; the next call (with garbage phone)
        # must still hit the limiter — silence is not free.
        for i in range(REGISTER_LIMIT):
            await async_client.post(
                "/api/auth/register",
                json={
                    "email": f"warmup{i}@example.com",
                    "password": "password123",
                    "name": f"Warm {i}",
                    "phone": "1234567890",  # invalid — silently stored as None
                },
            )
        r = await async_client.post(
            "/api/auth/register",
            json={
                "email": "final@example.com",
                "password": "password123",
                "name": "Final",
                "phone": "garbage",
            },
        )
        assert r.status_code == 429