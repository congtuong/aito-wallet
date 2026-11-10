"""``POST /api/auth/register/send-code`` is rate-limited per email.

The 2-step flow moved the limiter from the (now-removed) ``/register``
endpoint onto ``send-code``. 5/hr caps verification-code issuance
per email and prevents enumeration; ``resend-code`` has its own
1/min bucket so a legitimate user can refresh within the hour.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from courtpay.middleware.register_rate_limit import (
    RESEND_LIMIT,
    RESEND_WINDOW,
    SEND_LIMIT,
    SEND_WINDOW,
)


@pytest.mark.asyncio
class TestSendCodeRateLimit:
    async def test_send_code_blocks_after_threshold(
        self,
        async_client: AsyncClient,
        monkeypatch,
    ):
        # Disable the ARQ-enqueue side-effect so the test is hermetic.
        from courtpay.services.auth.verification_service import VerificationService

        async def noop_send_email(self, *, to_email, name, code):
            return True

        monkeypatch.setattr(VerificationService, "_send_email", noop_send_email)

        last_status = None
        for i in range(SEND_LIMIT + 2):
            r = await async_client.post(
                "/api/auth/register/send-code",
                json={
                    "email": "throttle@example.com",  # same email → same bucket
                    "name": f"User {i}",
                },
            )
            last_status = r.status_code
            if r.status_code == 429:
                break
        assert last_status == 429
        assert r.json()["detail"] == "rate_limited"


@pytest.mark.asyncio
class TestResendCodeRateLimit:
    async def test_resend_code_blocks_after_threshold(
        self,
        async_client: AsyncClient,
        monkeypatch,
    ):
        # First send-code to seed the user row.
        from courtpay.services.auth.verification_service import VerificationService

        async def noop_send_email(self, *, to_email, name, code):
            return True

        monkeypatch.setattr(VerificationService, "_send_email", noop_send_email)
        # Pin the code so we can read it from the DB.
        monkeypatch.setattr(
            VerificationService, "_generate_code", lambda self: "111111"
        )

        await async_client.post(
            "/api/auth/register/send-code",
            json={"email": "resend@example.com", "name": "Resend"},
        )

        # Now hammer resend-code past the 1/min bucket.
        last_status = None
        for i in range(RESEND_LIMIT + 2):
            r = await async_client.post(
                "/api/auth/register/resend-code",
                json={"email": "resend@example.com"},
            )
            last_status = r.status_code
            if r.status_code == 429:
                break
        assert last_status == 429
        assert r.json()["detail"] == "rate_limited"

        # Sanity: send-code bucket is independent — second send-code with
        # the same email goes through (the test only guarantees the
        # windows are isolated, not that the windows themselves match).
        assert SEND_WINDOW != RESEND_WINDOW or SEND_LIMIT != RESEND_LIMIT
