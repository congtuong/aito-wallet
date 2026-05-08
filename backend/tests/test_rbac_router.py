import uuid
import pytest
from unittest.mock import patch
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import get_db
from app.models.tenant_member import TenantMember
from app.models.tenant import Tenant
from app.shared.dependencies import get_tenant_member, get_admin_member, security
from fastapi.security import HTTPAuthorizationCredentials

@pytest.mark.asyncio
async def test_non_admin_cannot_add_member(db_session):
    """A regular member should be blocked from adding new members (RBAC)."""
    tenant_id = uuid.uuid4()
    # Create tenant and member
    tenant = Tenant(id=tenant_id, name="Test Group", invite_code="test123")
    regular_member = TenantMember(id=uuid.uuid4(), tenant_id=tenant_id, name="Regular Joe", role="member")
    db_session.add_all([tenant, regular_member])
    await db_session.flush()

    # Dependency overrides
    async def override_get_db():
        yield db_session

    async def override_get_tenant_member():
        return regular_member

    async def override_security():
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    app.dependency_overrides[security] = override_security

    with patch("app.shared.dependencies.verify_token") as mock_verify:
        mock_verify.return_value = {"role": "user", "sub": str(uuid.uuid4())}

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                f"/api/tenants/{tenant_id}/members",
                json={"name": "New Guy", "role": "member"}
            )

            # Should be 403 because regular_member is not admin/owner
            assert response.status_code == 403
            assert response.json()["detail"] == "Admin permissions required"

    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_non_admin_cannot_update_tenant(db_session):
    """A regular member should be blocked from updating tenant settings."""
    tenant_id = uuid.uuid4()
    tenant = Tenant(id=tenant_id, name="Old Name", invite_code="test123")
    regular_member = TenantMember(id=uuid.uuid4(), tenant_id=tenant_id, name="Regular Joe", role="member")
    db_session.add_all([tenant, regular_member])
    await db_session.flush()

    async def override_get_db():
        yield db_session

    async def override_get_tenant_member():
        return regular_member

    async def override_security():
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    app.dependency_overrides[security] = override_security

    with patch("app.shared.dependencies.verify_token") as mock_verify:
        mock_verify.return_value = {"role": "user", "sub": str(uuid.uuid4())}

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.patch(
                f"/api/tenants/{tenant_id}",
                json={"name": "New Name"}
            )

            assert response.status_code == 403
            assert response.json()["detail"] == "Admin permissions required"

    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_admin_can_add_member(db_session):
    """An admin member should be allowed to add new members."""
    tenant_id = uuid.uuid4()
    tenant = Tenant(id=tenant_id, name="Test Group", invite_code="test123")
    admin_member = TenantMember(id=uuid.uuid4(), tenant_id=tenant_id, name="Admin Boss", role="admin")
    db_session.add_all([tenant, admin_member])
    await db_session.flush()

    async def override_get_db():
        yield db_session

    async def override_get_tenant_member():
        return admin_member

    async def override_security():
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    app.dependency_overrides[security] = override_security

    with patch("app.shared.dependencies.verify_token") as mock_verify:
        mock_verify.return_value = {"role": "user", "sub": str(uuid.uuid4())}

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                f"/api/tenants/{tenant_id}/members",
                json={"name": "New Guy", "role": "member"}
            )

            # Should be 201 Created
            assert response.status_code == 201
            assert response.json()["name"] == "New Guy"

    app.dependency_overrides.clear()

# Helper for overrides is handled inside each test for scope
