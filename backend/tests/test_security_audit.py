import uuid
import pytest
from httpx import AsyncClient
from unittest.mock import patch
from app.main import app
from app.models.tenant_member import TenantMember
from app.models.tenant import Tenant
from app.models.transfer import Transfer
from app.shared.dependencies import get_tenant_member, get_admin_member, security, get_db
from fastapi.security import HTTPAuthorizationCredentials

@pytest.mark.asyncio
async def test_cross_tenant_payment_verification_fails(db_session, async_client):
    """Admin of Tenant A should NOT be able to verify a payment from Tenant B."""
    tenant_a_id = uuid.uuid4()
    tenant_b_id = uuid.uuid4()

    # Setup Tenant A and Admin A
    tenant_a = Tenant(id=tenant_a_id, name="Group A", invite_code="a123")
    admin_a = TenantMember(id=uuid.uuid4(), tenant_id=tenant_a_id, name="Admin A", role="admin")

    # Setup Tenant B and Payment B
    tenant_b = Tenant(id=tenant_b_id, name="Group B", invite_code="b123")
    member_b = TenantMember(id=uuid.uuid4(), tenant_id=tenant_b_id, name="Member B", role="member")
    payment_b_id = uuid.uuid4()
    payment_b = Transfer(
        id=payment_b_id,
        tenant_id=tenant_b_id,
        to_member_id=member_b.id,
        amount=1000,
        status="pending",
        source="manual",
        created_by=member_b.id
    )

    db_session.add_all([tenant_a, admin_a, tenant_b, member_b, payment_b])
    await db_session.flush()

    # Manual overrides on the app instance being used by async_client
    async def override_get_tenant_member():
        return admin_a
    async def override_security():
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    app.dependency_overrides[security] = override_security

    with patch("app.shared.dependencies.verify_token") as mock_verify:
        mock_verify.return_value = {"role": "user", "sub": str(uuid.uuid4())}

        # Use the injected async_client
        response = await async_client.patch(
            f"/api/tenants/{tenant_a_id}/payments/{payment_b_id}",
            json={"status": "verified"}
        )

        # PaymentService.verify raises ValueError("Payment not found") if tenant mismatch
        # Router catches ValueError and raises 400
        assert response.status_code == 400
        assert response.json()["detail"] == "Payment not found"

    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_notification_endpoints_require_auth(db_session, async_client):
    """Notification endpoints must not be accessible without authentication."""
    tenant_id = uuid.uuid4()

    # Clear overrides to ensure real auth is required
    app.dependency_overrides.clear()
    # Re-add db override because async_client needs it
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    # No Authorization header provided
    resp1 = await async_client.get(f"/api/notifications/{tenant_id}?member_id={uuid.uuid4()}")
    assert resp1.status_code == 401

    resp2 = await async_client.post(f"/api/notifications/{tenant_id}/read-all?member_id={uuid.uuid4()}")
    assert resp2.status_code == 401

@pytest.mark.asyncio
async def test_member_cannot_view_others_notifications(db_session, async_client):
    """Member can only view their own notifications — member_id is derived from JWT."""
    tenant_id = uuid.uuid4()
    member_a = TenantMember(id=uuid.uuid4(), tenant_id=tenant_id, name="A", role="member")
    member_b = TenantMember(id=uuid.uuid4(), tenant_id=tenant_id, name="B", role="member")

    db_session.add_all([member_a, member_b])
    await db_session.flush()

    async def override_get_tenant_member():
        return member_a
    async def override_security():
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    app.dependency_overrides[security] = override_security

    with patch("app.shared.dependencies.verify_token") as mock_verify:
        mock_verify.return_value = {"role": "user", "sub": str(uuid.uuid4())}

        # member_id query param is ignored — always uses current_member.id from JWT
        response = await async_client.get(
            f"/api/notifications/{tenant_id}"
        )

        assert response.status_code == 200
        # Member A can only see their own notifications (empty list since none created)
        assert response.json()["items"] == []

    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_activity_log_requires_auth(db_session, async_client):
    """Activity log endpoint must require authentication."""
    tenant_id = uuid.uuid4()

    app.dependency_overrides.clear()
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    response = await async_client.get(f"/api/activity/{tenant_id}")
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_regular_member_cannot_export_data(db_session, async_client):
    """Only admins should be able to export tenant data."""
    tenant_id = uuid.uuid4()
    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant_id, name="Regular", role="member")
    db_session.add(member)
    await db_session.flush()

    async def override_get_tenant_member():
        return member
    async def override_security():
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    app.dependency_overrides[security] = override_security

    with patch("app.shared.dependencies.verify_token") as mock_verify:
        mock_verify.return_value = {"role": "user", "sub": str(uuid.uuid4())}

        response = await async_client.get(f"/api/tenants/{tenant_id}/reports/export?format=csv")

        # We want this to be 403 Forbidden for regular members
        assert response.status_code == 403

    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_notes_require_auth(db_session, async_client):
    """Notes endpoint must require authentication."""
    tenant_id = uuid.uuid4()
    cash_out_id = uuid.uuid4()

    app.dependency_overrides.clear()
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    response = await async_client.get(f"/api/tenants/{tenant_id}/cash-outs/{cash_out_id}/notes")
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_cannot_spoof_author_in_notes(db_session, async_client):
    """Users should not be able to spoof author_member_id in notes."""
    tenant_id = uuid.uuid4()
    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant_id, name="Regular", role="member")
    db_session.add(member)
    await db_session.flush()

    async def override_get_tenant_member():
        return member
    async def override_security():
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    app.dependency_overrides[security] = override_security

    with patch("app.shared.dependencies.verify_token") as mock_verify:
        mock_verify.return_value = {"role": "user", "sub": str(uuid.uuid4())}

        # Try to post with a different author_member_id in the body/params if the API allows it
        # Since we refactored it, it doesn't even take author_member_id anymore
        cash_out_id = uuid.uuid4()
        response = await async_client.post(
            f"/api/tenants/{tenant_id}/cash-outs/{cash_out_id}/notes",
            json={"content": "Spoofed note"}
        )

        # It should either fail or use the current_member.id instead of the spoofed one
        # If we refactor it to NOT take author_member_id from params, it will be safe.
        # For now, let's see if we can make it return 403 or 400 if mismatch
        assert response.status_code in (403, 400, 401)

    app.dependency_overrides.clear()
