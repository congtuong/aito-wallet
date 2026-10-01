"""Tests for ghost-portal rate limiting.

The verify endpoint is limited to 10 calls per IP per hour. The 11th call must
return 429.
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.middleware.ghost_rate_limit import limiter
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember


@pytest_asyncio.fixture(autouse=True)
async def _reset_limiter():
    """Wipe in-memory limiter state between tests."""
    limiter.reset()
    yield
    limiter.reset()


@pytest.mark.asyncio
class TestGhostVerifyRateLimit:
    async def test_eleventh_verify_returns_429(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        """11th verify attempt within 1h from same IP must return 429."""
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Rate Limit Ghost",
            phone="0909000001",
            pin="123456",
        )
        db_session.add(ghost)
        await db_session.flush()

        url = "/api/ghost/verify"
        params = {
            "tenant_id": str(test_tenant.id),
            "share_token": str(test_tenant.share_token),
        }
        body = {"member_id": str(ghost.id), "pin": "wrong"}

        # First 10 attempts must be allowed (they will return 401 wrong-pin,
        # but the rate-limit gate fires first and lets them through).
        for i in range(10):
            r = await client.post(url, params=params, json=body)
            assert r.status_code == 401, f"attempt {i + 1} expected 401 got {r.status_code}"
            assert "Invalid PIN" in r.json()["detail"]

        # 11th attempt must be blocked by the limiter (429).
        blocked = await client.post(url, params=params, json=body)
        assert blocked.status_code == 429
        assert "Too many" in blocked.json()["detail"]

    async def test_rate_limit_status_returns_remaining(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        """rate-limit-status must report remaining quota."""
        params = {
            "tenant_id": str(test_tenant.id),
            "share_token": str(test_tenant.share_token),
        }
        r = await client.get("/api/ghost/rate-limit-status", params=params)
        assert r.status_code == 200
        body = r.json()
        assert body["verify_remaining"] == 10
        assert body["set_pin_remaining"] == 10
