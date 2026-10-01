"""Phase 09 — Activity log audit surface.

Each ghost/member/share-token mutation must produce exactly one
``ActivityLog`` row with a dot-notation event name:

- ``pin.changed``        -> ghost change-pin endpoint
- ``pin.reset``          -> admin member pin reset
- ``share_token.rotated`` -> admin share-token rotation

Audit rows are immutable: no PATCH/PUT/DELETE on the activity endpoint.
"""
from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest
import pytest_asyncio
from fastapi.security import HTTPAuthorizationCredentials
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_token
from app.middleware.ghost_rate_limit import limiter
from app.models.activity_log import ActivityLog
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
class TestPinChangedAudit:
    async def test_pin_changed_writes_audit(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
    ):
        """A successful ghost change-pin must write a single ``pin.changed`` row."""
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Pin Change Ghost",
            phone="0909000101",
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

        rows = (
            await db_session.execute(
                select(ActivityLog).where(
                    ActivityLog.tenant_id == test_tenant.id,
                    ActivityLog.action == "pin.changed",
                )
            )
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].entity_id == ghost.id
        assert rows[0].changes is not None
        assert rows[0].changes.get("member_id") == str(ghost.id)


@pytest.mark.asyncio
class TestPinResetAudit:
    async def test_pin_reset_writes_audit(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        """Admin-triggered member pin reset must write a ``pin.reset`` row."""
        target = TenantMember(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            name="Reset Target",
            phone="0909000202",
            pin="111111",
        )
        db_session.add(target)
        await db_session.flush()

        # Override auth so get_admin_member resolves to the admin fixture.
        from app.main import app
        from app.shared.dependencies import get_tenant_member, security

        async def _override_member():
            return admin_member

        async def _override_security():
            return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

        app.dependency_overrides[get_tenant_member] = _override_member
        app.dependency_overrides[security] = _override_security
        try:
            with patch("app.shared.dependencies.verify_token") as mock_verify:
                mock_verify.return_value = {
                    "role": "user",
                    "sub": str(admin_member.user_id or uuid.uuid4()),
                }
                r = await client.post(
                    f"/api/tenants/{test_tenant.id}/members/{target.id}/pin/reset",
                    json={"pin": "222222"},
                )
            assert r.status_code in (200, 204), r.text
        finally:
            app.dependency_overrides.pop(get_tenant_member, None)
            app.dependency_overrides.pop(security, None)

        rows = (
            await db_session.execute(
                select(ActivityLog).where(
                    ActivityLog.tenant_id == test_tenant.id,
                    ActivityLog.action == "pin.reset",
                )
            )
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].entity_id == target.id


@pytest.mark.asyncio
class TestShareTokenRotatedAudit:
    async def test_share_token_rotated_writes_audit(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        """Rotating the share token must write a ``share_token.rotated`` row."""
        from app.main import app
        from app.shared.dependencies import get_tenant_member, security

        async def _override_member():
            return admin_member

        async def _override_security():
            return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

        app.dependency_overrides[get_tenant_member] = _override_member
        app.dependency_overrides[security] = _override_security
        try:
            with patch("app.shared.dependencies.verify_token") as mock_verify:
                mock_verify.return_value = {
                    "role": "user",
                    "sub": str(admin_member.user_id or uuid.uuid4()),
                }
                r = await client.post(
                    f"/api/tenants/{test_tenant.id}/share-token/rotate"
                )
            assert r.status_code == 200, r.text
        finally:
            app.dependency_overrides.pop(get_tenant_member, None)
            app.dependency_overrides.pop(security, None)

        rows = (
            await db_session.execute(
                select(ActivityLog).where(
                    ActivityLog.tenant_id == test_tenant.id,
                    ActivityLog.action == "share_token.rotated",
                )
            )
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].entity_id == test_tenant.id
        assert rows[0].changes is not None
        assert rows[0].changes.get("tenant_id") == str(test_tenant.id)


@pytest.mark.asyncio
class TestActivityLogImmutable:
    async def test_no_mutation_routes_on_activity(
        self,
    ):
        """The activity endpoints must be read-only — no PATCH/PUT/DELETE."""
        from app.main import app

        forbidden = {"PATCH", "PUT", "DELETE"}
        seen: list[tuple[str, str]] = []
        for route in app.routes:
            path = getattr(route, "path", None)
            if not path:
                continue
            if "/activity" not in path:
                continue
            methods = getattr(route, "methods", set()) or set()
            for method in methods:
                if method.upper() in forbidden:
                    seen.append((method.upper(), path))

        assert seen == [], (
            "Activity routes must be immutable; found mutation methods: "
            f"{seen}"
        )
