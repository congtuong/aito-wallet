"""Tests for the service-to-service authentication path.

The MCP server calls backend as an internal service: it proves who it
is with ``X-Service-Key`` and names the member it acts for with
``X-Member-Id``. These tests pin the parts that must not drift:

- the key is verified before anything else happens,
- the named member is re-read from the database, not trusted,
- a member of another tenant is refused,
- an archived member is refused,
- a request without a key falls through to the JWT path unchanged.
"""
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.main import app
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.shared import service_auth
from tests.conftest import make_db_override

SERVICE_KEY = "test-service-key-please-32-chars-min"  # pragma: allowlist secret


@pytest.fixture
def service_key(monkeypatch):
    """Configure the service key on the settings object the app reads."""
    monkeypatch.setattr(
        service_auth.settings, "SERVICE_API_KEY", SERVICE_KEY, raising=False
    )
    return SERVICE_KEY


@pytest.fixture
def service_headers():
    def _headers(member_id: uuid.UUID, tenant_id: uuid.UUID | None = None) -> dict:
        headers = {
            "X-Service-Key": SERVICE_KEY,
            "X-Member-Id": str(member_id),
        }
        if tenant_id is not None:
            headers["X-Tenant-Id"] = str(tenant_id)
        return headers

    return _headers


async def _make_tenant_with_member(
    db_session: AsyncSession, *, role: str = "member", archived: bool = False
) -> tuple[Tenant, TenantMember]:
    tenant = Tenant(
        id=uuid.uuid4(), name="Service Tenant", invite_code=f"svc{uuid.uuid4().hex[:8]}"
    )
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=uuid.uuid4(),
        name=f"Member {uuid.uuid4().hex[:6]}",
        balance=0,
        role=role,
    )
    if archived:
        from datetime import datetime, timezone

        member.archived_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db_session.add(member)
    await db_session.flush()
    return tenant, member


def _client(db_session: AsyncSession) -> AsyncClient:
    app.dependency_overrides[get_db] = make_db_override(db_session)
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def _resolve_through_service(
    db_session: AsyncSession,
    tenant: Tenant,
    member: TenantMember,
    headers: dict,
):
    """Call a tenant-member-scoped route with the service credential."""
    async with _client(db_session) as client:
        return await client.get(
            f"/api/tenants/{tenant.id}/members/resolve",
            params={"name": member.name},
            headers=headers,
        )


@pytest.mark.asyncio
async def test_service_key_resolves_acting_member(
    db_session: AsyncSession, service_key, service_headers
):
    """A valid service key + member id resolves the acting member."""
    tenant, member = await _make_tenant_with_member(db_session)

    response = await _resolve_through_service(
        db_session, tenant, member, service_headers(member.id, tenant.id)
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(member.id)


@pytest.mark.asyncio
async def test_missing_service_key_is_unauthorized(
    db_session: AsyncSession, service_key
):
    """No key at all means no credentials — 401, not an anonymous call."""
    tenant, member = await _make_tenant_with_member(db_session)

    response = await _resolve_through_service(
        db_session, tenant, member, {"X-Member-Id": str(member.id)}
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_wrong_service_key_is_unauthorized(
    db_session: AsyncSession, service_key, service_headers
):
    """A wrong key is rejected before the member claim is looked at."""
    tenant, member = await _make_tenant_with_member(db_session)

    headers = service_headers(member.id, tenant.id)
    headers["X-Service-Key"] = "not-the-key"

    response = await _resolve_through_service(db_session, tenant, member, headers)

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_forged_member_from_another_tenant_is_rejected(
    db_session: AsyncSession, service_key, service_headers
):
    """A member id from another tenant does not resolve — 404, not access."""
    tenant, member = await _make_tenant_with_member(db_session)
    other_tenant, other_member = await _make_tenant_with_member(db_session)

    response = await _resolve_through_service(
        db_session, tenant, other_member, service_headers(other_member.id, tenant.id)
    )

    assert response.status_code == 404
    assert other_tenant.id != tenant.id


@pytest.mark.asyncio
async def test_tenant_header_mismatch_is_rejected(
    db_session: AsyncSession, service_key, service_headers
):
    """A tenant header that disagrees with the route's tenant is refused."""
    tenant, member = await _make_tenant_with_member(db_session)
    other_tenant, _ = await _make_tenant_with_member(db_session)

    response = await _resolve_through_service(
        db_session, tenant, member, service_headers(member.id, other_tenant.id)
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_archived_member_is_rejected(
    db_session: AsyncSession, service_key, service_headers
):
    """An archived member cannot act."""
    tenant, member = await _make_tenant_with_member(db_session, archived=True)

    response = await _resolve_through_service(
        db_session, tenant, member, service_headers(member.id, tenant.id)
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_missing_member_header_is_unauthorized(
    db_session: AsyncSession, service_key
):
    """A service call without an acting member is refused."""
    tenant, _member = await _make_tenant_with_member(db_session)

    response = await _resolve_through_service(
        db_session, tenant, _member, {"X-Service-Key": SERVICE_KEY}
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_service_path_disabled_without_configured_key(
    db_session: AsyncSession, monkeypatch
):
    """With no key configured, a service call is refused — fail closed."""
    monkeypatch.setattr(
        service_auth.settings, "SERVICE_API_KEY", None, raising=False
    )
    tenant, member = await _make_tenant_with_member(db_session)

    response = await _resolve_through_service(
        db_session,
        tenant,
        member,
        {
            "X-Service-Key": "whatever",
            "X-Member-Id": str(member.id),
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_admin_role_is_enforced_on_service_calls(
    db_session: AsyncSession, service_key, service_headers
):
    """The service key grants no authority: role checks still apply."""
    tenant, member = await _make_tenant_with_member(db_session, role="member")

    async with _client(db_session) as client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={"name": "New Ghost", "role": "member"},
            headers=service_headers(member.id, tenant.id),
        )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_service_path_reaches_the_events_write_path(db_session, service_key):
    """The email-gated event route accepts the service credential.

    The email gate exists to stop a self-registered, unverified account
    from writing to tenant state. An internal caller is re-authenticated
    and its member claim re-validated, so the gate does not apply — and
    the agent path keeps the authorization it had before MCP became an
    HTTP client.
    """
    from courtpay.models.tenant import Tenant
    from courtpay.models.tenant_member import TenantMember

    tenant = Tenant(
        id=uuid.uuid4(), name="Service Tenant", invite_code=f"svc{uuid.uuid4().hex[:8]}"
    )
    db_session.add(tenant)
    await db_session.flush()
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=uuid.uuid4(),
        name="Event Actor",
        role="member",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()

    async with _client(db_session) as client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/events",
            json={
                "title": "Service-created event",
                "start_time": "2026-11-01T10:00:00Z",
                "end_time": "2026-11-01T12:00:00Z",
                "location": "Court A",
            },
            headers={
                "X-Service-Key": SERVICE_KEY,
                "X-Member-Id": str(member.id),
                "X-Tenant-Id": str(tenant.id),
            },
        )

    assert response.status_code == 201, response.text
    assert response.json()["created_by_name"] == "Event Actor"


@pytest.mark.asyncio
async def test_events_route_still_requires_a_verified_email_for_jwt_callers(
    db_session,
):
    """The JWT branch of the event route keeps the email gate."""
    from courtpay.models.tenant import Tenant
    from courtpay.models.tenant_member import TenantMember
    from courtpay.models.user import User

    tenant = Tenant(
        id=uuid.uuid4(), name="Service Tenant", invite_code=f"svc{uuid.uuid4().hex[:8]}"
    )
    db_session.add(tenant)
    await db_session.flush()
    # An unverified user — the gate must still refuse them.
    user = User(
        id=uuid.uuid4(),
        name="Unverified",
        email=f"unverified-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        email_verified_at=None,
    )
    db_session.add(user)
    await db_session.flush()
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user.id,
        name="Unverified Member",
        role="member",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()

    from courtpay.auth.jwt import create_token

    token = create_token(str(user.id))
    async with _client(db_session) as client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/events",
            json={
                "title": "Should be refused",
                "start_time": "2026-11-01T10:00:00Z",
                "end_time": "2026-11-01T12:00:00Z",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "email_not_verified"
