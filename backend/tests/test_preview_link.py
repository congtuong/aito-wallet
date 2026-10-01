"""Tests for the ghost preview-link endpoint."""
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
    limiter.reset()
    yield
    limiter.reset()


@pytest.mark.asyncio
class TestPreviewLink:
    async def test_returns_ghost_matches_for_phone(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        """Returns ghosts (user_id IS NULL) across tenants whose phone matches."""
        # A linked user must NOT appear (user_id is set).
        linked_member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=uuid.uuid4(),
            name="Linked Member",
            phone="0909000021",
            pin="123456",
        )
        # A ghost with matching phone in test_tenant.
        ghost_in_tenant = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Ghost In Tenant",
            phone="0909000022",
            pin="123456",
        )
        # A ghost with matching phone in another tenant.
        other_tenant = Tenant(
            id=uuid.uuid4(),
            name="Other Tenant",
            invite_code="other-ev",
            share_token=uuid.uuid4(),
        )
        db_session.add(other_tenant)
        await db_session.flush()
        ghost_in_other = TenantMember(
            id=uuid.uuid4(),
            tenant_id=other_tenant.id,
            name="Ghost In Other",
            phone="0909000022",
            pin="123456",
        )
        # A ghost with a different phone — must NOT match.
        ghost_unrelated = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Unrelated Ghost",
            phone="0909000099",
            pin="123456",
        )

        for m in (linked_member, ghost_in_tenant, ghost_in_other, ghost_unrelated):
            db_session.add(m)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/preview-link",
            params={
                "tenant_id": str(test_tenant.id),
                "share_token": str(test_tenant.share_token),
            },
            json={"phone": "0909000022"},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        names = sorted(m["name"] for m in body["matches"])
        assert names == ["Ghost In Other", "Ghost In Tenant"]

        # Every match must include tenant_id + tenant_name + member_id + name + ghost_for.
        for m in body["matches"]:
            assert "tenant_id" in m
            assert "tenant_name" in m
            assert "member_id" in m
            assert "name" in m
            assert "ghost_for" in m

    async def test_no_matches_returns_empty(
        self,
        client: AsyncClient,
        test_tenant: Tenant,
    ):
        """Phone that no ghost has returns empty matches list."""
        r = await client.post(
            "/api/ghost/preview-link",
            params={
                "tenant_id": str(test_tenant.id),
                "share_token": str(test_tenant.share_token),
            },
            json={"phone": "0000000000"},
        )
        assert r.status_code == 200
        assert r.json() == {"matches": []}

    async def test_invalid_share_token_rejected(
        self,
        client: AsyncClient,
        test_tenant: Tenant,
    ):
        """Wrong share_token returns 401 (gate)."""
        r = await client.post(
            "/api/ghost/preview-link",
            params={
                "tenant_id": str(test_tenant.id),
                "share_token": str(uuid.uuid4()),
            },
            json={"phone": "0909000022"},
        )
        assert r.status_code == 401

    async def test_e164_stored_phone_found_via_raw_input(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        """Ghost stored as E.164 is matched when user types raw phone."""
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="E164 Ghost",
            phone="+84911112222",
            pin="123456",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/ghost/preview-link",
            params={
                "tenant_id": str(test_tenant.id),
                "share_token": str(test_tenant.share_token),
            },
            json={"phone": "0911112222"},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert len(body["matches"]) == 1
        assert body["matches"][0]["member_id"] == str(ghost.id)
