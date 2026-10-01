"""Tests for the ghost change-pin endpoint."""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_token
from app.middleware.ghost_rate_limit import limiter
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember


def _ghost_headers(member: TenantMember) -> dict:
    sub = str(member.user_id) if member.user_id else str(member.id)
    token = create_token(
        user_id=sub,
        extra_payload={
            "member_id": str(member.id),
            "tenant_id": str(member.tenant_id),
            "role": "ghost",
        },
    )
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture(autouse=True)
async def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


@pytest.mark.asyncio
class TestChangePin:
    async def test_wrong_old_pin_returns_401(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        """Wrong old_pin must be rejected with 401; PIN must not change."""
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Old Pin Ghost",
            phone="0909000011",
            pin="123456",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/change-pin",
            headers=_ghost_headers(ghost),
            params={
                "tenant_id": str(test_tenant.id),
                "share_token": str(test_tenant.share_token),
            },
            json={"old_pin": "999999", "new_pin": "567890"},
        )
        assert r.status_code == 401
        assert "Invalid current PIN" in r.json()["detail"]

        await db_session.refresh(ghost)
        assert ghost.pin == "123456"

    async def test_correct_old_pin_succeeds(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        """Correct old_pin + valid new_pin must succeed and persist the new PIN."""
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Happy Path Ghost",
            phone="0909000012",
            pin="123456",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/change-pin",
            headers=_ghost_headers(ghost),
            params={
                "tenant_id": str(test_tenant.id),
                "share_token": str(test_tenant.share_token),
            },
            json={"old_pin": "123456", "new_pin": "567890"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["message"] == "PIN changed successfully"

        await db_session.refresh(ghost)
        assert ghost.pin == "567890"

    async def test_change_pin_requires_ghost_jwt(
        self,
        client: AsyncClient,
        test_tenant: Tenant,
    ):
        """Without a JWT, change-pin must be rejected."""
        r = await client.post(
            "/api/ghost/change-pin",
            params={
                "tenant_id": str(test_tenant.id),
                "share_token": str(test_tenant.share_token),
            },
            json={"old_pin": "123456", "new_pin": "567890"},
        )
        assert r.status_code in (401, 403)
