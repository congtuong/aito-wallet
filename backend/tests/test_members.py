"""Tests for the post-ghost-deprecation member surface.

Phase 1 removed the ``POST /api/tenants/{id}/members`` endpoint and
the ``MemberService.add`` ghost-create path. New members now arrive via
the share-token join (``TenantService.join``), so this file exercises
that contract: the member row is created with a real ``user_id`` and
the list/update/remove operations still work.
"""
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.main import app
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.members.service import (
    AmbiguousMemberError,
    MemberService,
)
from courtpay.services.tenants.service import TenantService
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.dependencies import get_tenant_member


async def _setup_with_members(db_session: AsyncSession, count: int = 2):
    """Create one owner, one tenant, and ``count`` joiner members.

    The joiner accounts are real ``User`` rows; ``TenantService.join``
    is the entry point that wires them to the tenant. Returns
    ``(tenant, joiner_users, joiner_members)``.
    """
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email=f"owner-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",
        name="Owner",
    )
    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")

    joiner_users = []
    joiner_members = []
    for i in range(count):
        joiner = await user_repo.create(
            id=uuid.uuid4(),
            email=f"joiner-{i}-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
            password_hash="hash",
            name=f"Joiner {i}",
        )
        joiner.phone = f"+8490000{i:04d}"  # noqa: E501 — unique per loop
        await db_session.flush()
        member = await tenant_service.join(joiner.id, tenant.invite_code)
        joiner_users.append(joiner)
        joiner_members.append(member)
    return tenant, joiner_users, joiner_members


@pytest.mark.asyncio
async def test_join_tenant_writes_real_user_id(db_session: AsyncSession):
    """Joining a tenant creates a ``TenantMember`` linked to a real User."""
    tenant, [joiner], [member] = await _setup_with_members(db_session, count=1)

    assert member.id is not None
    assert member.tenant_id == tenant.id
    assert member.user_id == joiner.id  # NOT NULL — no ghost shape
    assert member.role == "member"


@pytest.mark.asyncio
async def test_join_tenant_twice_by_same_user_raises(db_session: AsyncSession):
    """A user who is already a member cannot re-join the same tenant.

    Re-joining produces a second ``TenantMember`` row pointing at the
    same ``user_id``; the service refuses with ``Already a member``.
    """
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email=f"owner-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",
        name="Owner",
    )
    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")

    user = await user_repo.create(
        id=uuid.uuid4(),
        email=f"a-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",
        name="A",
    )
    user.phone = "+84987654321"
    await db_session.flush()

    await tenant_service.join(user.id, tenant.invite_code)
    with pytest.raises(ValueError, match="Already a member"):
        await tenant_service.join(user.id, tenant.invite_code)


@pytest.mark.asyncio
async def test_list_members_includes_real_users(db_session: AsyncSession):
    """``MemberService.list`` returns real-user rows, no ghosts."""
    tenant, joiner_users, joiner_members = await _setup_with_members(
        db_session, count=2
    )

    member_service = MemberService(db_session)
    members, total = await member_service.list(tenant.id)

    assert total == 3  # owner + 2 joiners
    member_names = {m.name for m in members}
    for joiner in joiner_users:
        assert joiner.name in member_names
    for m in members:
        assert m.user_id is not None  # no ghosts


@pytest.mark.asyncio
async def test_update_member_name(db_session: AsyncSession):
    """``MemberService.update`` still works for rename."""
    tenant, [_], [member] = await _setup_with_members(db_session, count=1)

    member_service = MemberService(db_session)
    updated = await member_service.update(tenant.id, member.id, name="Updated Name")

    assert updated.name == "Updated Name"


@pytest.mark.asyncio
async def test_remove_member_soft_deletes(db_session: AsyncSession):
    """``MemberService.remove`` soft-deletes; the row is preserved with
    ``archived_at`` set so historical transfers / events still resolve."""
    tenant, [_], [member] = await _setup_with_members(db_session, count=1)

    member_service = MemberService(db_session)
    await member_service.remove(tenant.id, member.id)

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    retrieved = await member_repo.get_by_id(member.id)
    assert retrieved is not None
    assert retrieved.archived_at is not None
    active_members, _ = await member_service.list(tenant.id)
    assert member.id not in {m.id for m in active_members}


@pytest.mark.asyncio
async def test_update_member_requires_matching_tenant(db_session: AsyncSession):
    """Editing a member that belongs to another tenant fails."""
    tenant, [_], [member] = await _setup_with_members(db_session, count=1)
    other_tenant = Tenant(
        id=uuid.uuid4(), name="Other Club", invite_code="other12345"
    )
    db_session.add(other_tenant)
    await db_session.flush()

    member_service = MemberService(db_session)
    with pytest.raises(ValueError, match="Member not found"):
        await member_service.update(other_tenant.id, member.id, name="X")


@pytest.mark.asyncio
async def test_remove_member_requires_matching_tenant(db_session: AsyncSession):
    """Removing a member that belongs to another tenant fails."""
    tenant, [_], [member] = await _setup_with_members(db_session, count=1)
    other_tenant = Tenant(
        id=uuid.uuid4(), name="Other Club", invite_code="other12345"
    )
    db_session.add(other_tenant)
    await db_session.flush()

    member_service = MemberService(db_session)
    with pytest.raises(ValueError, match="Member not found"):
        await member_service.remove(other_tenant.id, member.id)


# --- Phase 01 (domain consolidation): member create + name resolve ---

# Backend had no member-create route before this phase: MCP's
# ``add_member`` wrote rows with ``user_id=NULL`` and no ``pin_hash``,
# so the members it added could not authenticate at all. The route now
# creates a usable member — a linked account, or a ghost with a PIN —
# and the resolve endpoint turns a name into an id for name-based tools.


async def _tenant_with_admin(db_session: AsyncSession) -> tuple[Tenant, TenantMember]:
    tenant = Tenant(
        id=uuid.uuid4(), name="Members Tenant", invite_code=f"mem{uuid.uuid4().hex[:8]}"
    )
    db_session.add(tenant)
    await db_session.flush()

    admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=uuid.uuid4(),
        name="Admin",
        role="admin",
        balance=0,
    )
    db_session.add(admin)
    await db_session.flush()
    return tenant, admin


def _client(db_session: AsyncSession, member: TenantMember) -> AsyncClient:
    async def override_get_db():
        yield db_session

    async def override_get_tenant_member():
        return member

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.mark.asyncio
async def test_member_me_returns_the_callers_role(db_session: AsyncSession):
    """The app shell and portal route on the caller's own role."""
    tenant, admin = await _tenant_with_admin(db_session)

    client = _client(db_session, admin)
    async with client:
        response = await client.get(
            f"/api/tenants/{tenant.id}/members/me"
        )
    app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(admin.id)
    assert body["role"] == "admin"
    assert body["name"] == "Admin"


@pytest.mark.asyncio
async def test_create_ghost_member_returns_usable_pin(db_session: AsyncSession):
    """A member without an account gets a PIN — otherwise it cannot log in."""
    tenant, admin = await _tenant_with_admin(db_session)

    client = _client(db_session, admin)
    async with client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={"name": "Ghost Player", "phone": "+84900111000"},
        )

    app.dependency_overrides.clear()

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Ghost Player"
    assert body["user_id"] is None
    assert body["pin"] is not None
    assert len(body["pin"]) == 6
    assert body["pin"].isdigit()

    # The stored row holds a hash, never the plaintext.
    member = await db_session.get(TenantMember, uuid.UUID(body["id"]))
    assert member is not None
    assert member.user_id is None
    assert member.pin_hash
    assert member.pin_hash != body["pin"]


@pytest.mark.asyncio
async def test_created_ghost_can_authenticate_with_the_returned_pin(
    db_session: AsyncSession,
):
    """The returned PIN is the one the member's credentials accept."""
    from courtpay.auth.password import verify_password

    tenant, admin = await _tenant_with_admin(db_session)

    client = _client(db_session, admin)
    async with client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={"name": "Ghost Player", "phone": "+84900333000"},
        )
    app.dependency_overrides.clear()

    body = response.json()
    member = await db_session.get(TenantMember, uuid.UUID(body["id"]))
    assert verify_password(body["pin"], member.pin_hash)


@pytest.mark.asyncio
async def test_create_member_with_user_id_links_the_account(db_session: AsyncSession):
    """A member created with ``user_id`` is linked to that account."""
    tenant, admin = await _tenant_with_admin(db_session)
    user = User(
        id=uuid.uuid4(),
        name="Real User",
        email=f"real-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",
    )
    db_session.add(user)
    await db_session.flush()

    client = _client(db_session, admin)
    async with client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={
                "name": "Linked Player",
                "phone": "+84900444000",
                "user_id": str(user.id),
            },
        )
    app.dependency_overrides.clear()

    assert response.status_code == 201
    body = response.json()
    assert body["user_id"] == str(user.id)
    # A linked member authenticates with its account — no PIN needed.
    assert body["pin"] is None


@pytest.mark.asyncio
async def test_create_member_rejects_duplicate_phone(db_session: AsyncSession):
    """A phone already used in this tenant is refused."""
    tenant, admin = await _tenant_with_admin(db_session)

    client = _client(db_session, admin)
    async with client:
        first = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={"name": "First", "phone": "+84900222000"},
        )
        second = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={"name": "Second", "phone": "+84900222000"},
        )
    app.dependency_overrides.clear()

    assert first.status_code == 201
    assert second.status_code == 400


@pytest.mark.asyncio
async def test_create_member_rejects_user_already_in_tenant(db_session: AsyncSession):
    """An account that is already a member cannot be added twice."""
    tenant, admin = await _tenant_with_admin(db_session)
    user = User(
        id=uuid.uuid4(),
        name="Dupe",
        email=f"dupe-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",
    )
    db_session.add(user)
    await db_session.flush()
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user.id,
        name="Existing",
        role="member",
        balance=0,
    )
    db_session.add(member)
    await db_session.flush()

    client = _client(db_session, admin)
    async with client:
        response = await client.post(
            f"/api/tenants/{tenant.id}/members",
            json={
                "name": "Again",
                "phone": "+84900555000",
                "user_id": str(user.id),
            },
        )
    app.dependency_overrides.clear()

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_resolve_member_by_exact_name(db_session: AsyncSession):
    """Resolve turns an exact name into the member's id."""
    tenant, admin = await _tenant_with_admin(db_session)
    target = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=uuid.uuid4(),
        name="Nguyễn Văn A",
        role="member",
        balance=0,
    )
    db_session.add(target)
    await db_session.flush()

    client = _client(db_session, admin)
    async with client:
        response = await client.get(
            f"/api/tenants/{tenant.id}/members/resolve",
            params={"name": "Nguyễn Văn A"},
        )
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["id"] == str(target.id)
    assert response.json()["name"] == "Nguyễn Văn A"


@pytest.mark.asyncio
async def test_resolve_member_by_id(db_session: AsyncSession):
    """An explicit member id resolves too."""
    tenant, admin = await _tenant_with_admin(db_session)
    target = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=uuid.uuid4(),
        name="By Id",
        role="member",
        balance=0,
    )
    db_session.add(target)
    await db_session.flush()

    client = _client(db_session, admin)
    async with client:
        response = await client.get(
            f"/api/tenants/{tenant.id}/members/resolve",
            params={"name": str(target.id)},
        )
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["id"] == str(target.id)


@pytest.mark.asyncio
async def test_resolve_unknown_member_is_404(db_session: AsyncSession):
    """An unknown name is a 404."""
    tenant, admin = await _tenant_with_admin(db_session)

    client = _client(db_session, admin)
    async with client:
        response = await client.get(
            f"/api/tenants/{tenant.id}/members/resolve",
            params={"name": "Nobody"},
        )
    app.dependency_overrides.clear()

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_resolve_archived_member_is_404(db_session: AsyncSession):
    """An archived member is not a participant — it does not resolve."""
    from datetime import datetime, timezone

    tenant, admin = await _tenant_with_admin(db_session)
    archived = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=uuid.uuid4(),
        name="Gone",
        role="member",
        balance=0,
        archived_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db_session.add(archived)
    await db_session.flush()

    client = _client(db_session, admin)
    async with client:
        response = await client.get(
            f"/api/tenants/{tenant.id}/members/resolve",
            params={"name": "Gone"},
        )
    app.dependency_overrides.clear()

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_resolve_ambiguous_name_is_409(db_session: AsyncSession):
    """Two members with the same name are reported, not silently picked."""
    tenant, admin = await _tenant_with_admin(db_session)
    for _ in range(2):
        db_session.add(
            TenantMember(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                user_id=uuid.uuid4(),
                name="Twin",
                role="member",
                balance=0,
            )
        )
    await db_session.flush()

    client = _client(db_session, admin)
    async with client:
        response = await client.get(
            f"/api/tenants/{tenant.id}/members/resolve",
            params={"name": "Twin"},
        )
    app.dependency_overrides.clear()

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_service_resolve_raises_ambiguous(db_session: AsyncSession):
    """The service layer signals ambiguity with a typed error."""
    tenant, _admin = await _tenant_with_admin(db_session)
    for _ in range(2):
        db_session.add(
            TenantMember(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                user_id=uuid.uuid4(),
                name="Twin",
                role="member",
                balance=0,
            )
        )
    await db_session.flush()

    service = MemberService(db_session)
    with pytest.raises(AmbiguousMemberError) as excinfo:
        await service.resolve(tenant.id, "Twin")

    assert len(excinfo.value.candidates) == 2


@pytest.mark.asyncio
async def test_member_listing_excludes_archived_by_default(db_session: AsyncSession):
    """Archived members stay out of the default listing."""
    from datetime import datetime, timezone

    tenant, _admin = await _tenant_with_admin(db_session)
    db_session.add(
        TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            user_id=uuid.uuid4(),
            name="Archived One",
            role="member",
            balance=0,
            archived_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
    )
    await db_session.flush()

    service = MemberService(db_session)
    items, _total = await service.list(tenant.id)
    assert all(item.name != "Archived One" for item in items)
