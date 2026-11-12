"""Password endpoints must not be an unlimited guess/email machine.

The PIN login and the join flow were throttled; email+password login and the
reset-mail endpoint were not, so an attacker could brute-force a password or
use the app to mail-bomb an address.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestLoginThrottle:
    async def test_eleventh_attempt_for_one_account_is_rate_limited(
        self, client: AsyncClient
    ):
        body = {"email": "nobody@example.com", "password": "wrong-password"}  # pragma: allowlist secret

        for _ in range(10):
            response = await client.post("/api/auth/login", json=body)
            assert response.status_code == 401, response.text

        blocked = await client.post("/api/auth/login", json=body)
        assert blocked.status_code == 429
        assert blocked.json()["detail"] == "rate_limited"
        assert blocked.headers["retry-after"] == "900"

    async def test_case_variants_share_one_bucket(self, client: AsyncClient):
        for email in (
            "Victim@Example.com",
            "victim@example.com",
            "VICTIM@EXAMPLE.COM",
        ) * 4:
            await client.post(
                "/api/auth/login",
                json={"email": email, "password": "wrong"},  # pragma: allowlist secret
            )

        blocked = await client.post(
            "/api/auth/login",
            json={"email": "viCtIm@ExAmPlE.com", "password": "wrong"},  # pragma: allowlist secret
        )
        assert blocked.status_code == 429


@pytest.mark.asyncio
class TestPasswordResetThrottle:
    async def test_reset_mail_is_capped_per_address(self, client: AsyncClient):
        body = {"email": "target@example.com"}

        for _ in range(3):
            response = await client.post("/api/auth/forgot-password", json=body)
            assert response.status_code == 202, response.text

        blocked = await client.post("/api/auth/forgot-password", json=body)
        assert blocked.status_code == 429
        assert blocked.headers["retry-after"] == "3600"


@pytest.mark.asyncio
class TestWriteFanOutThrottle:
    async def test_creating_expenses_is_capped_per_member(
        self, client: AsyncClient, db_session, test_tenant, admin_member
    ):
        """Each create notifies every participant; a loop must stop at the cap."""
        from courtpay.main import app
        from courtpay.shared.dependencies import get_tenant_member
        from courtpay.middleware.register_rate_limit import limiter

        limiter.reset()

        async def _override_member():
            return admin_member

        app.dependency_overrides[get_tenant_member] = _override_member
        payload = {
            "paid_by": str(admin_member.id),
            "title": "Court",
            "category": "booking",
            "line_items": [
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 1000,
                    "participant_ids": [str(admin_member.id)],
                }
            ],
        }
        try:
            for _ in range(30):
                created = await client.post(
                    f"/api/tenants/{test_tenant.id}/cash-outs", json=payload
                )
                assert created.status_code in (201, 200), created.text

            blocked = await client.post(
                f"/api/tenants/{test_tenant.id}/cash-outs", json=payload
            )
        finally:
            app.dependency_overrides.pop(get_tenant_member, None)
            limiter.reset()

        assert blocked.status_code == 429
        assert blocked.headers["retry-after"] == "3600"

    async def test_oversized_payload_is_rejected_before_any_work(
        self, client: AsyncClient, test_tenant, admin_member
    ):
        """An unbounded line-item list was one-request work for the API."""
        from courtpay.main import app
        from courtpay.shared.dependencies import get_tenant_member

        async def _override_member():
            return admin_member

        app.dependency_overrides[get_tenant_member] = _override_member
        try:
            response = await client.post(
                f"/api/tenants/{test_tenant.id}/cash-outs",
                json={
                    "paid_by": str(admin_member.id),
                    "category": "booking",
                    "line_items": [
                        {
                            "description": "x",
                            "quantity": 1,
                            "unit_price": 1000,
                            "participant_ids": [str(admin_member.id)],
                        }
                    ]
                    * 101,
                },
            )
        finally:
            app.dependency_overrides.pop(get_tenant_member, None)

        assert response.status_code == 422
