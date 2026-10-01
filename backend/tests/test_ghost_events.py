"""Tests for the ghost-event endpoints (PIN-authed member voting + share_token gate)."""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_token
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


def _share_query(test_tenant: Tenant) -> dict:
    """Query params for the per-tenant share_token gate."""
    return {"share_token": str(test_tenant.share_token)}


@pytest.mark.asyncio
class TestGhostEvents:
    async def test_ghost_can_vote_and_get_view(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        # Create a second member as a ghost candidate (no user_id required)
        ghost_member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Ghost Bobby",
            pin="123456",
        )
        db_session.add(ghost_member)
        await db_session.flush()

        # Host (admin) creates the event
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers={"Authorization": f"Bearer {create_token(user_id=str(admin_member.user_id))}"},
            json={"title": "Ghost test"},
        )
        assert create.status_code == 201
        event_id = create.json()["id"]

        # Ghost votes
        vote_resp = await client.post(
            f"/api/ghost/events/{event_id}/vote",
            headers=_ghost_headers(ghost_member),
            params=_share_query(test_tenant),
        )
        assert vote_resp.status_code == 201
        assert vote_resp.json()["voter_kind"] == "ghost"

        # View returns my_vote populated
        view = await client.get(
            f"/api/ghost/events/{event_id}",
            headers=_ghost_headers(ghost_member),
            params=_share_query(test_tenant),
        )
        assert view.status_code == 200
        body = view.json()
        assert body["vote_count"] == 1
        assert body["my_vote"] is not None
        assert body["my_vote"]["voter_kind"] == "ghost"

    async def test_ghost_vote_idempotent(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        ghost_member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Idempotent Ghost",
            pin="123456",
        )
        db_session.add(ghost_member)
        await db_session.flush()
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers={"Authorization": f"Bearer {create_token(user_id=str(admin_member.user_id))}"},
            json={"title": "Idempotent"},
        )
        event_id = create.json()["id"]

        r1 = await client.post(
            f"/api/ghost/events/{event_id}/vote",
            headers=_ghost_headers(ghost_member),
            params=_share_query(test_tenant),
        )
        r2 = await client.post(
            f"/api/ghost/events/{event_id}/vote",
            headers=_ghost_headers(ghost_member),
            params=_share_query(test_tenant),
        )
        assert r1.status_code == 201
        assert r2.status_code == 201
        assert r1.json()["id"] == r2.json()["id"]

    async def test_ghost_cannot_vote_after_close(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        ghost_member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Late Ghost",
            pin="123456",
        )
        db_session.add(ghost_member)
        await db_session.flush()
        admin_headers = {
            "Authorization": f"Bearer {create_token(user_id=str(admin_member.user_id))}"
        }
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=admin_headers,
            json={"title": "Close first"},
        )
        event_id = create.json()["id"]
        await client.post(
            f"/api/tenants/{test_tenant.id}/events/{event_id}/close-voting",
            headers=admin_headers,
        )
        resp = await client.post(
            f"/api/ghost/events/{event_id}/vote",
            headers=_ghost_headers(ghost_member),
            params=_share_query(test_tenant),
        )
        assert resp.status_code == 409

    async def test_ghost_cross_tenant_blocked(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        # Tenant A (existing test_tenant) gets an event
        admin_headers = {
            "Authorization": f"Bearer {create_token(user_id=str(admin_member.user_id))}"
        }
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=admin_headers,
            json={"title": "Tenant A event"},
        )
        event_id = create.json()["id"]

        # Tenant B has its own share_token + ghost member — must NOT see Tenant A's event
        tenant_b = Tenant(
            id=uuid.uuid4(),
            name="Tenant B",
            invite_code="b-ev",
            share_token=uuid.uuid4(),
        )
        db_session.add(tenant_b)
        await db_session.flush()
        ghost_b = TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant_b.id,
            name="Cross Ghost",
            pin="000000",
        )
        db_session.add(ghost_b)
        await db_session.flush()

        # ghost_b carries tenant_b's OWN share_token (gate passes) but the
        # event belongs to tenant_a → 404 (not in their tenant).
        view = await client.get(
            f"/api/ghost/events/{event_id}",
            headers=_ghost_headers(ghost_b),
            params={"share_token": str(tenant_b.share_token)},
        )
        assert view.status_code == 404

        # Sanity: ghost_b with tenant_a's share_token → 401 (gate mismatch).
        wrong = await client.get(
            f"/api/ghost/events/{event_id}",
            headers=_ghost_headers(ghost_b),
            params={"share_token": str(test_tenant.share_token)},
        )
        assert wrong.status_code == 401

    async def test_ghost_can_retract_vote(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        ghost_member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Retract Ghost",
            pin="123456",
        )
        db_session.add(ghost_member)
        await db_session.flush()
        admin_headers = {
            "Authorization": f"Bearer {create_token(user_id=str(admin_member.user_id))}"
        }
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=admin_headers,
            json={"title": "Retract"},
        )
        event_id = create.json()["id"]
        headers = _ghost_headers(ghost_member)
        share = _share_query(test_tenant)
        await client.post(
            f"/api/ghost/events/{event_id}/vote",
            headers=headers,
            params=share,
        )
        ret = await client.delete(
            f"/api/ghost/events/{event_id}/vote",
            headers=headers,
            params=share,
        )
        assert ret.status_code == 204

        view = await client.get(
            f"/api/ghost/events/{event_id}",
            headers=headers,
            params=share,
        )
        assert view.json()["vote_count"] == 0
        assert view.json()["my_vote"] is None

    async def test_ghost_wrong_share_token_rejected(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        """Voting with a bogus share_token returns 401 — tenant gate."""
        ghost_member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Wrong Token Ghost",
            pin="123456",
        )
        db_session.add(ghost_member)
        await db_session.flush()
        admin_headers = {
            "Authorization": f"Bearer {create_token(user_id=str(admin_member.user_id))}"
        }
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=admin_headers,
            json={"title": "Wrong token"},
        )
        event_id = create.json()["id"]

        bad_share = {"share_token": str(uuid.uuid4())}
        resp = await client.post(
            f"/api/ghost/events/{event_id}/vote",
            headers=_ghost_headers(ghost_member),
            params=bad_share,
        )
        assert resp.status_code == 401

    async def test_ghost_missing_share_token_rejected(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        """Voting without share_token query param returns 422 (FastAPI validation)."""
        ghost_member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Missing Token Ghost",
            pin="123456",
        )
        db_session.add(ghost_member)
        await db_session.flush()
        admin_headers = {
            "Authorization": f"Bearer {create_token(user_id=str(admin_member.user_id))}"
        }
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=admin_headers,
            json={"title": "Missing token"},
        )
        event_id = create.json()["id"]

        resp = await client.post(
            f"/api/ghost/events/{event_id}/vote",
            headers=_ghost_headers(ghost_member),
            # no params — share_token missing
        )
        # FastAPI rejects missing required Query param with 422
        assert resp.status_code in (401, 422)

    async def test_ghost_rotation_invalidates_request(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        """After admin rotates share_token, an in-flight ghost request with the
        OLD token must be rejected with 401. Validates the unified-rotation goal.
        """
        ghost_member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Rotate Ghost",
            pin="123456",
        )
        db_session.add(ghost_member)
        await db_session.flush()
        admin_headers = {
            "Authorization": f"Bearer {create_token(user_id=str(admin_member.user_id))}"
        }
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=admin_headers,
            json={"title": "Rotate test"},
        )
        event_id = create.json()["id"]

        # Capture the current token as OLD (before rotation).
        # Reload from DB so the in-session object doesn't get shadowed.
        await db_session.refresh(test_tenant)
        old_token = str(test_tenant.share_token)

        # First request with current token succeeds
        first = await client.get(
            f"/api/ghost/events/{event_id}",
            headers=_ghost_headers(ghost_member),
            params={"share_token": old_token},
        )
        assert first.status_code == 200

        # Admin rotates
        rotate = await client.post(
            f"/api/tenants/{test_tenant.id}/share-token/rotate",
            headers=admin_headers,
        )
        assert rotate.status_code == 200
        new_token = rotate.json()["share_token"]
        assert new_token != old_token

        # Expire the cached Tenant in the test session so the next query
        # actually reads the DB (rotation updated share_token in place).
        db_session.expire(test_tenant)

        # Same request now with OLD token must fail (401)
        stale = await client.get(
            f"/api/ghost/events/{event_id}",
            headers=_ghost_headers(ghost_member),
            params={"share_token": old_token},
        )
        assert stale.status_code == 401

        # New token works
        fresh = await client.get(
            f"/api/ghost/events/{event_id}",
            headers=_ghost_headers(ghost_member),
            params={"share_token": new_token},
        )
        assert fresh.status_code == 200
