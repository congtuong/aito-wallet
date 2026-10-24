"""RBAC tests for the post-ghost-deprecation member surface.

Phase 1 removed the ``POST /api/tenants/{id}/members`` endpoint
(manual member create is gone). New members arrive via the
share-token join. This file exercises RBAC for the remaining
admin-only endpoints (tenant rename, member update/remove).
"""
import uuid
from unittest.mock import patch

import pytest
from fastapi.security import HTTPAuthorizationCredentials
from httpx import ASGITransport, AsyncClient

from courtpay.database import get_db
from courtpay.main import app
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.shared.dependencies import get_tenant_member, security


def _override_dependencies(tenant_id, member, db_session):
    async def override_get_db():
        yield db_session

    async def override_get_tenant_member():
        return member

    async def override_security():
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    app.dependency_overrides[security] = override_security


@pytest.mark.asyncio
async def test_non_admin_cannot_update_tenant(db_session):
    """A regular member should be blocked from updating tenant settings."""
    tenant_id = uuid.uuid4()
    tenant = Tenant(
        id=tenant_id, name="Old Name", invite_code="test12345"
    )
    regular_member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=uuid.uuid4(),
        name="Regular Joe",
        role="member",
    )
    db_session.add_all([tenant, regular_member])
    await db_session.flush()
    _override_dependencies(tenant_id, regular_member, db_session)

    with patch("courtpay.shared.dependencies.verify_token") as mock_verify:
        mock_verify.return_value = {"role": "user", "sub": str(uuid.uuid4())}
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.patch(
                f"/api/tenants/{tenant_id}",
                json={"name": "New Name"},
            )
            assert response.status_code == 403
            assert response.json()["detail"] == "Admin permissions required"

    app.dependency_overrides.clear()
