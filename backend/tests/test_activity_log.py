"""Phase 09 — Activity log audit surface (post-ghost-deprecation).

Only the share-token-rotation path produces a real ``ActivityLog`` row:

- ``share_token.rotated`` -> admin share-token rotation

Audit rows are immutable: no PATCH/PUT/DELETE on the activity endpoint.
PIN events are gone with the ghost pathway.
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

from courtpay.middleware.register_rate_limit import limiter
from courtpay.models.activity_log import ActivityLog
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember


@pytest_asyncio.fixture(autouse=True)
async def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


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
        from courtpay.main import app
        from courtpay.shared.dependencies import get_tenant_member, security

        async def _override_member():
            return admin_member

        async def _override_security():
            return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

        app.dependency_overrides[get_tenant_member] = _override_member
        app.dependency_overrides[security] = _override_security
        try:
            with patch("courtpay.shared.dependencies.verify_token") as mock_verify:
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
        from courtpay.main import app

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
