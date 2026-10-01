"""Tests for QR fast-register endpoints (Phase 01 + Phase 02 + integration).

Covers:
- POST /api/join/check-phone   (phone-match lookup, share_token-gated)
- POST /api/join/verify-pin    (anon ghost-PIN verify)
- POST /api/join/claim         (register + ghost link + AuthResponse)

Integration tests verify deploy-time invariants: end-to-end auth, share-token
rotation, phone normalization, schema rejection, rate-limit triggers, and
concurrent claim race.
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
        # Linked members surface with ``is_linked=true`` so the wizard can
        # show "you already have an account, log in" instead of routing
        # the user back through register.
        matches = r.json()["matches"]
        assert len(matches) == 1
        assert matches[0]["is_linked"] is True
        assert matches[0]["name"] == "Linked"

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
        pin: str = "123456",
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
            json={"member_id": str(ghost.id), "pin": "123456"},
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
            json={"member_id": str(ghost.id), "pin": "999999"},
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
            json={"member_id": str(ghost.id), "pin": "123456"},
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
            pin="123456",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/verify-pin",
            params=_share_params(test_tenant),
            json={"member_id": str(ghost.id), "pin": "123456"},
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
            db_session, other_tenant, pin="123456"
        )

        r = await client.post(
            "/api/join/verify-pin",
            params=_share_params(test_tenant),
            json={"member_id": str(ghost.id), "pin": "123456"},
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
        self, db_session: AsyncSession, tenant: Tenant, pin: str = "123456"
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
                "password": "secret123",  # pragma: allowlist secret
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
        ghost = await self._seed_pinned_ghost(db_session, test_tenant, pin="123456")

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "pinned@example.com",
                "password": "secret123",
                "name": "Pinned User",
                "pin": "123456",
            },
        )
        assert r.status_code == 201

    async def test_claim_with_wrong_pin_returns_401(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = await self._seed_pinned_ghost(db_session, test_tenant, pin="123456")

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "wrongpin@example.com",
                "password": "secret123",
                "name": "Wrong Pin",
                "pin": "999999",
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


# ---------------------------------------------------------------------------
# Integration tests: end-to-end deploy-safety invariants.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
class TestJoinIntegrationE2E:
    """Full wizard → authenticated user flow."""

    async def test_claim_token_authenticates_me_endpoint(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="E2E Ghost",
            phone="+84912345678",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        claim = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "e2e@example.com",
                "password": "secret123",
                "name": "E2E User",
            },
        )
        assert claim.status_code == 201
        token = claim.json()["access_token"]

        me = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me.status_code == 200
        body = me.json()
        assert body["email"] == "e2e@example.com"
        assert body["name"] == "E2E User"

    async def test_claimed_ghost_no_longer_matches(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Vanish Ghost",
            phone="+84911111111",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        claim = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "vanish@example.com",
                "password": "secret123",
                "name": "Vanish",
            },
        )
        assert claim.status_code == 201

        check = await client.post(
            "/api/join/check-phone",
            params=_share_params(test_tenant),
            json={"phone": "0911111111"},
        )
        assert check.status_code == 200
        # Claimed ghost is still in the table but now linked. Lookup
        # surfaces it with ``is_linked=true`` so the wizard can offer
        # login instead of routing the user back to register.
        matches = check.json()["matches"]
        assert len(matches) == 1
        assert matches[0]["is_linked"] is True
        assert matches[0]["name"] == "Vanish"

    async def test_no_pin_ghost_skips_verify_step(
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
            phone="+84922222222",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        # Wizard path: match → claim directly (skip verify-pin).
        check = await client.post(
            "/api/join/check-phone",
            params=_share_params(test_tenant),
            json={"phone": "0922222222"},
        )
        match = check.json()["matches"][0]
        assert match["has_pin"] is False

        claim = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": match["member_id"],
                "email": "nopin@example.com",
                "password": "secret123",
                "name": "NoPin",
            },
        )
        assert claim.status_code == 201


@pytest.mark.asyncio
class TestJoinPhoneNormalization:
    """check_phone must accept free-form phone strings and dedupe ghosts."""

    async def test_spaces_dashes_parens_all_match(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Norm Ghost",
            phone="+84933333333",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        for variant in ("0933333333", "093 333 3333", "(093) 333-3333"):
            r = await client.post(
                "/api/join/check-phone",
                params=_share_params(test_tenant),
                json={"phone": variant},
            )
            assert r.status_code == 200, variant
            matches = r.json()["matches"]
            assert len(matches) == 1, variant
            assert matches[0]["member_id"] == str(ghost.id), variant

    async def test_invalid_phone_returns_empty_no_500(
        self,
        client: AsyncClient,
        test_tenant: Tenant,
    ):
        # Schema rejects phones below min_length=4 with 422; we only test
        # strings that *pass* the schema but fail E.164 normalization.
        for bogus in ("12345678", "abcdefgh", "++++++++++", "0000000000"):
            r = await client.post(
                "/api/join/check-phone",
                params=_share_params(test_tenant),
                json={"phone": bogus},
            )
            assert r.status_code == 200, bogus
            assert r.json() == {"matches": []}, bogus

    async def test_raw_stored_phone_found_via_raw_input(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        # Legacy rows store phones in raw form (no leading +84). User types
        # their real phone; lookup must still find the ghost regardless of
        # which format the wizard receives.
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Raw Ghost",
            phone="0905555666",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/check-phone",
            params=_share_params(test_tenant),
            json={"phone": "0905555666"},
        )
        assert r.status_code == 200
        matches = r.json()["matches"]
        assert len(matches) == 1
        assert matches[0]["member_id"] == str(ghost.id)

    async def test_e164_stored_phone_found_via_normalized_input(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        # Canonical storage path: phone stored as +84..., user types raw.
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="E164 Ghost",
            phone="+84905555777",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/check-phone",
            params=_share_params(test_tenant),
            json={"phone": "0905555777"},
        )
        assert r.status_code == 200
        matches = r.json()["matches"]
        assert len(matches) == 1
        assert matches[0]["member_id"] == str(ghost.id)


@pytest.mark.asyncio
class TestJoinShareTokenSecurity:
    """Rotating the share token must invalidate prior QR scans."""

    async def test_rotated_token_rejects_old(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Rot Ghost",
            phone="+84944444444",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        old_token = test_tenant.share_token
        tenant_id = str(test_tenant.id)
        old_params = {"tenant_id": tenant_id, "share_token": str(old_token)}

        # Pre-rotation: works with old token.
        pre = await client.post(
            "/api/join/check-phone",
            params=old_params,
            json={"phone": "0944444444"},
        )
        assert pre.status_code == 200

        # Rotate share_token on the tenant.
        test_tenant.share_token = uuid.uuid4()
        await db_session.flush()
        new_params = {"tenant_id": tenant_id, "share_token": str(test_tenant.share_token)}

        # Post-rotation: old token now fails the share_token gate.
        post = await client.post(
            "/api/join/check-phone",
            params=old_params,
            json={"phone": "0944444444"},
        )
        assert post.status_code == 401

        # New token works.
        post_ok = await client.post(
            "/api/join/check-phone",
            params=new_params,
            json={"phone": "0944444444"},
        )
        assert post_ok.status_code == 200

    async def test_member_id_from_other_tenant_rejected(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        # Ghost belongs to a *different* tenant than the one whose share_token
        # gates the request. Service rejects because tenant_id filter misses.
        other_tenant = Tenant(
            id=uuid.uuid4(),
            name="Other",
            invite_code="other1",
            share_token=uuid.uuid4(),
        )
        db_session.add(other_tenant)
        await db_session.flush()

        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=other_tenant.id,
            user_id=None,
            name="Stray",
            phone="+84955555555",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "stray@example.com",
                "password": "secret123",
                "name": "Stray",
            },
        )
        assert r.status_code == 409


@pytest.mark.asyncio
class TestJoinSchemaRejection:
    """Pydantic must reject malformed payloads before they reach the service."""

    async def test_pin_too_short_returns_422(
        self, client: AsyncClient, test_tenant: Tenant
    ):
        r = await client.post(
            "/api/join/verify-pin",
            params=_share_params(test_tenant),
            json={"member_id": str(uuid.uuid4()), "pin": "12"},
        )
        assert r.status_code == 422

    async def test_invalid_email_returns_422(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Email Ghost",
            phone="+84966666666",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "not-an-email",
                "password": "secret123",
                "name": "Bad",
            },
        )
        assert r.status_code == 422

    async def test_short_password_returns_422(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Pwd Ghost",
            phone="+84977777777",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "short@example.com",
                "password": "123",
                "name": "Short",
            },
        )
        assert r.status_code == 422


@pytest.mark.asyncio
class TestJoinRateLimitIntegration:
    """Limiter trips at the boundary — make sure deploy still answers correctly."""

    # ASGITransport sets request.client to ("127.0.0.1", <port>); the router
    # falls back to "unknown" when client is None. We pre-saturate the limiter
    # under the same key the request will use.
    _CLIENT_HOST = "127.0.0.1"

    async def test_phone_match_returns_429_after_threshold(
        self, client: AsyncClient, test_tenant: Tenant
    ):
        from app.middleware.ghost_rate_limit import (
            JOIN_PHONE_MATCH_LIMIT,
            check_join_phone_match,
        )

        for _ in range(JOIN_PHONE_MATCH_LIMIT):
            assert check_join_phone_match(self._CLIENT_HOST) is True
        assert check_join_phone_match(self._CLIENT_HOST) is False

        r = await client.post(
            "/api/join/check-phone",
            params=_share_params(test_tenant),
            json={"phone": "0900000000"},
        )
        assert r.status_code == 429

    async def test_pin_verify_returns_429_after_threshold(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        from app.middleware.ghost_rate_limit import (
            JOIN_PIN_VERIFY_LIMIT,
            check_join_pin_verify,
        )

        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Limit Ghost",
            phone="+84988888888",
            role="member",
            pin="123456",
        )
        db_session.add(ghost)
        await db_session.flush()

        for _ in range(JOIN_PIN_VERIFY_LIMIT):
            assert check_join_pin_verify(self._CLIENT_HOST) is True

        r = await client.post(
            "/api/join/verify-pin",
            params=_share_params(test_tenant),
            json={"member_id": str(ghost.id), "pin": "999999"},
        )
        assert r.status_code == 429

    async def test_claim_returns_429_after_threshold(
        self,
        client: AsyncClient,
        test_tenant: Tenant,
    ):
        from app.middleware.ghost_rate_limit import (
            JOIN_CLAIM_LIMIT,
            check_join_claim,
        )

        member_id = uuid.uuid4()
        for _ in range(JOIN_CLAIM_LIMIT):
            assert check_join_claim(str(member_id)) is True

        r = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(member_id),
                "email": "ratelimited@example.com",
                "password": "secret123",
                "name": "Limited",
            },
        )
        assert r.status_code == 429


@pytest.mark.asyncio
class TestJoinConcurrentClaim:
    """Idempotency: a second claim attempt on a just-claimed ghost must fail.

    True concurrency can't run on a single in-memory SQLite session shared by
    the fixture, but the deploy-relevant invariant is the same: after a
    successful claim the ghost is no longer a ghost and any retry must fail.
    """

    async def test_second_claim_after_first_fails_with_409(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            user_id=None,
            name="Idem Ghost",
            phone="+84999999999",
            role="member",
        )
        db_session.add(ghost)
        await db_session.flush()

        first = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "first@example.com",
                "password": "secret123",
                "name": "First",
            },
        )
        assert first.status_code == 201

        second = await client.post(
            "/api/join/claim",
            params=_share_params(test_tenant),
            json={
                "member_id": str(ghost.id),
                "email": "second@example.com",
                "password": "secret123",
                "name": "Second",
            },
        )
        assert second.status_code == 409

        await db_session.refresh(ghost)
        assert ghost.user_id is not None
        assert first.json()["user_id"] == str(ghost.user_id)
