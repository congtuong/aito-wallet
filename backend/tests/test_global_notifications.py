import pytest
import uuid
from httpx import AsyncClient
from app.models.notification import Notification
from app.models.tenant_member import TenantMember
from app.models.tenant import Tenant

@pytest.mark.asyncio
async def test_list_global_notifications(
    client: AsyncClient,
    auth_headers: dict,
    test_user,
    db_session
):
    """Test fetching notifications across multiple tenants."""
    # Create two tenants
    tenant1 = Tenant(id=uuid.uuid4(), name="Tenant 1", invite_code="CODE1")
    tenant2 = Tenant(id=uuid.uuid4(), name="Tenant 2", invite_code="CODE2")
    db_session.add_all([tenant1, tenant2])
    await db_session.flush()

    # Add user to both tenants
    member1 = TenantMember(id=uuid.uuid4(), tenant_id=tenant1.id, user_id=test_user.id, name="Member 1", role="member")
    member2 = TenantMember(id=uuid.uuid4(), tenant_id=tenant2.id, user_id=test_user.id, name="Member 2", role="member")
    db_session.add_all([member1, member2])
    await db_session.flush()

    # Add notifications to both
    n1 = Notification(
        id=uuid.uuid4(),
        tenant_id=tenant1.id,
        member_id=member1.id,
        type="test",
        title="Notif 1",
        is_read=False
    )
    n2 = Notification(
        id=uuid.uuid4(),
        tenant_id=tenant2.id,
        member_id=member2.id,
        type="test",
        title="Notif 2",
        is_read=False
    )
    db_session.add_all([n1, n2])
    await db_session.commit()

    # Fetch global notifications
    response = await client.get("/api/notifications/me", headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2

    # Check if tenant names are included
    titles = [n["title"] for n in data["items"]]
    tenant_names = [n["tenant_name"] for n in data["items"]]

    assert "Notif 1" in titles
    assert "Notif 2" in titles
    assert "Tenant 1" in tenant_names
    assert "Tenant 2" in tenant_names
