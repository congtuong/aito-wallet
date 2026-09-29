"""Tests for QR fast-register endpoints (Phase 01 + Phase 02).

Covers:
- POST /api/join/check-phone   (phone-match lookup, share_token-gated)
- POST /api/join/verify-pin    (anon ghost-PIN verify)
- POST /api/join/claim         (register + ghost link + AuthResponse)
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
    limiter.reset()
    yield
    limiter.reset()


def _share_params(tenant: Tenant) -> dict:
    return {
        "tenant_id": str(tenant.id),
        "share_token": str(tenant.share_token),
    }


@pytest.mark.asyncio
class TestJoinPhoneCheck:
    async def test_no_match_returns_empty_list(
        self, client: AsyncClient, test_tenant: Tenant
    ):
        r = await client.post(
            "/api/join/check-phone",
            params=_share_params(test_tenant),
            json={"phone": "0900000099"},
        )
        assert r.status_code == 200
        assert r.json() == {"matches": []}

    async def test_single_tenant_match_returns_match(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Alice",
            phone="+84901234567",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/check-phone",
            params=_share_params(test_tenant),
            json={"phone": "0901234567"},
        )
        assert r.status_code == 200
        body = r.json()
        assert len(body["matches"]) == 1
        match = body["matches"][0]
        assert match["member_id"] == str(ghost.id)
        assert match["name"] == "Alice"
        assert match["tenant_id"] == str(test_tenant.id)
        assert match["tenant_name"] == test_tenant.name
        assert match["has_pin"] is False

    async def test_multi_tenant_match_returns_all(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
    ):
        tenant_a = Tenant(
            id=uuid.uuid4(),
            name="Group A",
            invite_code="inv-a",
            share_token=uuid.uuid4(),
        )
        tenant_b = Tenant(
            id=uuid.uuid4(),
            name="Group B",
            invite_code="inv-b",
            share_token=uuid.uuid4(),
        )
        db_session.add_all([tenant_a, tenant_b])
        await db_session.flush()

        ghost_a = TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant_a.id,
            user_id=None,
            name="Alice A",
            phone="+84901234567",
            role="member",
        )
        ghost_b = TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant_b.id,
            user_id=None,
            name="Alice B",
            phone="+84901234567",
            role="member",
        )
        db_session.add_all([ghost_a, ghost_b])
        await db_session.flush()

        r = await client.post(
            "/api/join/check-phone",
            params=_share_params(tenant_a),
            json={"phone": "0901234567"},
        )
        assert r.status_code == 200
        matches = r.json()["matches"]
        names = {m["name"] for m in matches}
        assert names == {"Alice A", "Alice B"}

    async def test_archived_ghost_excluded(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        from datetime import datetime, timezone

        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Archived",
            phone="+84901234567",
            role="member",
            archived_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/check-phone",
            params=_share_params(test_tenant),
            json={"phone": "0901234567"},
        )
        assert r.status_code == 200
        assert r.json()["matches"] == []

    async def test_promoted_user_excluded(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        test_user,
    ):
        member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=test_user.id,
            name="Linked",
            phone="+84901234567",
            role="member",
        )
        db_session.add(member)
        await db_session.flush()

        r = await client.post(
            "/api/join/check-phone",
            params=_share_params(test_tenant),
            json={"phone": "0901234567"},
        )
        assert r.status_code == 200
        assert r.json()["matches"] == []

    async def test_invalid_share_token_returns_401(
        self, client: AsyncClient, test_tenant: Tenant
    ):
        r = await client.post(
            "/api/join/check-phone",
            params={
                "tenant_id": str(test_tenant.id),
                "share_token": str(uuid.uuid4()),
            },
            json={"phone": "0901234567"},
        )
        assert r.status_code == 401

    async def test_eleventh_call_per_ip_returns_429(
        self,
        client: AsyncClient,
        test_tenant: Tenant,
    ):
        params = _share_params(test_tenant)
        body = {"phone": "0900000000"}
        for _ in range(10):
            r = await client.post(
                "/api/join/check-phone", params=params, json=body
            )
            assert r.status_code == 200
        blocked = await client.post(
            "/api/join/check-phone", params=params, json=body
        )
        assert blocked.status_code == 429


@pytest.mark.asyncio
class TestJoinVerifyPin:
    async def _seed_ghost_with_pin(
        self,
        db_session: AsyncSession,
        tenant: Tenant,
        phone: str = "+84901234567",
        pin: str = "1234",
    ) -> TenantMember:
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            user_id=None,
            name="Pin Ghost",
            phone=phone,
            role="member",
            pin=pin,
        )
        db_session.add(ghost)
        await db_session.flush()
        return ghost

    async def test_correct_pin_returns_verified(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = await self._seed_ghost_with_pin(db_session, test_tenant)
        r = await client.post(
            "/api/join/verify-pin",
            params=_share_params(test_tenant),
            json={"member_id": str(ghost.id), "pin": "1234"},
        )
        assert r.status_code == 200
        assert r.json() == {"verified": True}

    async def test_wrong_pin_returns_401(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = await self._seed_ghost_with_pin(db_session, test_tenant)
        r = await client.post(
            "/api/join/verify-pin",
            params=_share_params(test_tenant),
            json={"member_id": str(ghost.id), "pin": "9999"},
        )
        assert r.status_code == 401

    async def test_ghost_without_pin_returns_400(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="NoPin",
            phone="+84901234567",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/verify-pin",
            params=_share_params(test_tenant),
            json={"member_id": str(ghost.id), "pin": "1234"},
        )
        assert r.status_code == 400

    async def test_already_claimed_returns_404(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        test_user,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=test_user.id,
            name="Claimed",
            phone="+84901234567",
            role="member",
            pin="1234",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/verify-pin",
            params=_share_params(test_tenant),
            json={"member_id": str(ghost.id), "pin": "1234"},
        )
        assert r.status_code == 404

    async def test_cross_tenant_member_returns_404(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        other_tenant = Tenant(
            id=uuid.uuid4(),
            name="Other",
            invite_code="inv-other",
            share_token=uuid.uuid4(),
        )
        db_session.add(other_tenant)
        await db_session.flush()

        ghost = await self._seed_ghost_with_pin(
            db_session, other_tenant, pin="1234"
        )

        r = await client.post(
            "/api/join/verify-pin",
            params=_share_params(test_tenant),
            json={"member_id": str(ghost.id), "pin": "1234"},
        )
        assert r.status_code == 404


@pytest.mark.asyncio
class TestJoinClaim:
    async def _seed_no_pin_ghost(
        self, db_session: AsyncSession, tenant: Tenant, phone: str = "+84901234567"
    ) -> TenantMember:
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            user_id=None,
            name="NoPin Ghost",
            phone=phone,
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()
        return ghost

    async def _seed_pinned_ghost(
        self, db_session: AsyncSession, tenant: Tenant, pin: str = "1234"
    ) -> TenantMember:
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            user_id=None,
            name="Pinned Ghost",
            phone="+84901234567",
            role="member",
            pin=pin,
        )
        db_session.add(ghost)
        await db_session.flush()
        return ghost

    async def test_successful_claim_returns_auth_tokens(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = await self._seed_no_pin_ghost(db_session, test_tenant)

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "claim@example.com",
                "password": "secret123",
                "name": "Claimed Name",
            },
        )
        assert r.status_code == 201
        body = r.json()
        assert "access_token" in body
        assert "refresh_token" in body
        assert body["email"] == "claim@example.com"
        assert body["name"] == "Claimed Name"

        await db_session.refresh(ghost)
        assert ghost.user_id is not None
        assert ghost.name == "Claimed Name"

    async def test_claim_with_pin_required_passes(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = await self._seed_pinned_ghost(db_session, test_tenant, pin="1234")

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "pinned@example.com",
                "password": "secret123",
                "name": "Pinned User",
                "pin": "1234",
            },
        )
        assert r.status_code == 201

    async def test_claim_with_wrong_pin_returns_401(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = await self._seed_pinned_ghost(db_session, test_tenant, pin="1234")

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "wrongpin@example.com",
                "password": "secret123",
                "name": "Wrong Pin",
                "pin": "9999",
            },
        )
        assert r.status_code == 401

    async def test_claim_with_existing_email_returns_409(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        test_user,
    ):
        ghost = await self._seed_no_pin_ghost(db_session, test_tenant)

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": test_user.email,
                "password": "secret123",
                "name": "Dup",
            },
        )
        assert r.status_code == 409

    async def test_claim_already_claimed_member_returns_409(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        test_user,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=test_user.id,
            name="Claimed",
            phone="+84901234567",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "fresh@example.com",
                "password": "secret123",
                "name": "Fresh",
            },
        )
        assert r.status_code == 409