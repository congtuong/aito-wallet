import pytest
import uuid
from httpx import AsyncClient
from app.models.notification import Notification
from app.models.tenant_member import TenantMember
from app.models.tenant import Tenant
from app.models.user import User


async def _create_multi_tenant_setup(db_session, user_id):
    """Helper: create two tenants with notifications for the given user."""
    tenant1 = Tenant(id=uuid.uuid4(), name="Tenant A", invite_code="MULTI1")
    tenant2 = Tenant(id=uuid.uuid4(), name="Tenant B", invite_code="MULTI2")
    db_session.add_all([tenant1, tenant2])
    await db_session.flush()

    member1 = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant1.id,
        user_id=user_id,
        name="Member A",
        role="member",
    )
    member2 = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant2.id,
        user_id=user_id,
        name="Member B",
        role="member",
    )
    db_session.add_all([member1, member2])
    await db_session.flush()

    n1 = Notification(
        id=uuid.uuid4(),
        tenant_id=tenant1.id,
        member_id=member1.id,
        type="payment",
        title="Payment received",
        message="You received 500k",
        is_read=False,
    )
    n2 = Notification(
        id=uuid.uuid4(),
        tenant_id=tenant2.id,
        member_id=member2.id,
        type="transfer",
        title="Transfer completed",
        message="Transfer done",
        is_read=False,
    )
    db_session.add_all([n1, n2])
    await db_session.commit()

    return tenant1, tenant2, member1, member2, n1, n2


# --- Global mark single notification as read ---


@pytest.mark.asyncio
async def test_mark_global_notification_read(
    client: AsyncClient,
    auth_headers: dict,
    test_user,
    db_session,
):
    """User can mark a single notification as read via global endpoint."""
    _, _, _, _, _, n2 = await _create_multi_tenant_setup(db_session, test_user.id)

    response = await client.patch(
        f"/api/notifications/me/{n2.id}/read",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True

    # Verify notification is now read
    await db_session.refresh(n2)
    assert n2.is_read is True


@pytest.mark.asyncio
async def test_mark_global_notification_read_not_found(
    client: AsyncClient,
    auth_headers: dict,
    test_user,
    db_session,
):
    """Returns success=false for non-existent notification."""
    fake_id = uuid.uuid4()

    response = await client.patch(
        f"/api/notifications/me/{fake_id}/read",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is False


@pytest.mark.asyncio
async def test_mark_global_notification_read_other_user(
    client: AsyncClient,
    auth_headers: dict,
    test_user,
    db_session,
):
    """User cannot mark another user's notification as read."""
    _, _, _, _, n1, _ = await _create_multi_tenant_setup(db_session, test_user.id)

    # Create a different user who is NOT a member
    other_user = User(
        id=uuid.uuid4(),
        name="Other User",
        email="other@example.com",
        password_hash="hash",  # pragma: allowlist secret
    )
    db_session.add(other_user)
    await db_session.commit()

    from app.auth.jwt import create_token

    other_token = create_token(str(other_user.id))
    other_headers = {"Authorization": f"Bearer {other_token}"}

    response = await client.patch(
        f"/api/notifications/me/{n1.id}/read",
        headers=other_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is False

    # Verify notification is still unread
    await db_session.refresh(n1)
    assert n1.is_read is False


# --- Global mark all as read ---


@pytest.mark.asyncio
async def test_mark_all_global_read(
    client: AsyncClient,
    auth_headers: dict,
    test_user,
    db_session,
):
    """User can mark all notifications as read across all tenants."""
    _, _, _, _, n1, n2 = await _create_multi_tenant_setup(db_session, test_user.id)

    response = await client.post(
        "/api/notifications/me/read-all",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["count"] == 2

    # Verify both notifications are now read
    await db_session.refresh(n1)
    await db_session.refresh(n2)
    assert n1.is_read is True
    assert n2.is_read is True


@pytest.mark.asyncio
async def test_mark_all_global_read_already_read(
    client: AsyncClient,
    auth_headers: dict,
    test_user,
    db_session,
):
    """Mark all read returns count=0 when all already read."""
    _, _, _, _, n1, n2 = await _create_multi_tenant_setup(db_session, test_user.id)

    # Mark them read first
    n1.is_read = True
    n2.is_read = True
    await db_session.commit()

    response = await client.post(
        "/api/notifications/me/read-all",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["count"] == 0


@pytest.mark.asyncio
async def test_mark_all_global_read_unauthenticated(
    client: AsyncClient,
    db_session,
):
    """Unauthenticated request returns 401 or 403."""
    response = await client.post("/api/notifications/me/read-all")
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_mark_global_read_unauthenticated(
    client: AsyncClient,
    db_session,
):
    """Unauthenticated single mark-read returns 401 or 403."""
    fake_id = uuid.uuid4()
    response = await client.patch(f"/api/notifications/me/{fake_id}/read")
    assert response.status_code in (401, 403)
