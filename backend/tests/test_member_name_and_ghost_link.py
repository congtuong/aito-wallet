import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.members.service import MemberService
from app.services.tenants.service import TenantService
from app.services.auth.service import AuthService
from app.shared.repository import SQLAlchemyRepository


@pytest.mark.asyncio
async def test_create_tenant_sets_member_name_from_user(db_session: AsyncSession):
    """Creating a tenant should set the owner member's name from user."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="John Doe",
        phone="1234567890",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(user.id, "My Club")

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await member_repo.get_all(tenant_id=tenant.id, user_id=user.id)
    assert len(members) == 1
    assert members[0].name == "John Doe"
    assert members[0].phone == "1234567890"


@pytest.mark.asyncio
async def test_join_tenant_sets_member_name_from_user(db_session: AsyncSession):
    """Joining a tenant should set the member's name from user."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Owner Name",
    )
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Jane Doe",
        phone="0987654321",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")

    member = await tenant_service.join(new_user.id, tenant.invite_code)

    assert member.name == "Jane Doe"
    assert member.phone == "0987654321"


@pytest.mark.asyncio
async def test_join_links_existing_ghost_when_phone_matches(db_session: AsyncSession):
    """Joining a tenant with matching phone should link ghost instead of creating duplicate."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Owner",
    )
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Real User",
        phone="1234567890",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")

    member_service = MemberService(db_session)
    ghost = await member_service.add(
        tenant_id=tenant.id,
        name="Ghost Name",
        phone="1234567890",
        role="member",
    )

    # Join should link the ghost, not create a new member
    member = await tenant_service.join(new_user.id, tenant.invite_code)

    # Should have the same ID as the ghost (linked, not new)
    assert member.id == ghost.id
    assert member.user_id == new_user.id
    assert member.name == "Real User"  # Updated from user's name
    assert member.phone == "1234567890"
    assert member.role == "member"

    # Verify no duplicate member was created
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    all_members = await member_repo.get_all(tenant_id=tenant.id)
    assert len(all_members) == 2  # Owner + linked ghost


@pytest.mark.asyncio
async def test_join_creates_new_member_when_no_ghost_exists(db_session: AsyncSession):
    """Joining a tenant without matching ghost should create a new member."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Owner",
    )
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="New User",
        phone="1111111111",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")

    # Create a ghost with different phone
    member_service = MemberService(db_session)
    await member_service.add(
        tenant_id=tenant.id,
        name="Ghost",
        phone="9999999999",
        role="member",
    )

    # Join should create a new member
    member = await tenant_service.join(new_user.id, tenant.invite_code)

    assert member.user_id == new_user.id
    assert member.name == "New User"
    assert member.phone == "1111111111"

    # Verify we have 3 members (Owner + Ghost + New User)
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    all_members = await member_repo.get_all(tenant_id=tenant.id)
    assert len(all_members) == 3


@pytest.mark.asyncio
async def test_auto_link_ghost_updates_name_from_user(db_session: AsyncSession):
    """auto_link_ghost should update ghost's name from user profile."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")

    member_service = MemberService(db_session)
    ghost = await member_service.add(
        tenant_id=tenant.id,
        name="Old Ghost Name",
        phone="1234567890",
        role="member",
    )

    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Real User Name",
        phone="1234567890",
    )

    # Link ghost
    await member_service.auto_link_ghost(new_user.id, "1234567890", new_user.name)

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    linked_member = await member_repo.get_by_id(ghost.id)
    assert linked_member.user_id == new_user.id
    assert linked_member.name == "Real User Name"  # Name should be updated


@pytest.mark.asyncio
async def test_register_calls_auto_link_ghost(async_client: AsyncClient):
    """Register endpoint should call auto_link_ghost to link ghost members."""
    # Create owner and tenant first
    register_owner = await async_client.post(
        "/api/auth/register",
        json={
            "email": "owner@example.com",
            "password": "SecurePass123!",  # pragma: allowlist secret
            "name": "Owner",
        },
    )
    assert register_owner.status_code == 200
    owner_token = register_owner.json()["token"]

    # Create a tenant
    tenant_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"name": "Test Club"},
    )
    assert tenant_response.status_code == 201
    tenant_id = tenant_response.json()["id"]

    # Add a ghost member with a specific phone
    ghost_response = await async_client.post(
        f"/api/tenants/{tenant_id}/members",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "name": "Ghost Member",
            "phone": "5555555555",
        },
    )
    assert ghost_response.status_code == 201

    # Register a new user with matching phone — should NOT auto-link
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "newuser@example.com",
            "password": "SecurePass123!",  # pragma: allowlist secret
            "name": "Real User",
            "phone": "5555555555",
        },
    )
    assert register_response.status_code == 200
    new_token = register_response.json()["token"]

    # Verify ghost was NOT linked during registration (security)
    members_response = await async_client.get(
        f"/api/tenants/{tenant_id}/members",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert members_response.status_code == 200
    members = members_response.json()["items"]

    # Ghost should still be unlinked (name unchanged)
    ghost_member = next((m for m in members if m["phone"] == "5555555555"), None)
    assert ghost_member is not None
    assert ghost_member["name"] == "Ghost Member"  # NOT renamed to "Real User"

    # Now the user joins the tenant via invite code — ghost SHOULD link
    tenant_data = await async_client.get(
        f"/api/tenants/{tenant_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    invite_code = tenant_data.json()["invite_code"]

    join_response = await async_client.post(
        "/api/tenants/join",
        headers={"Authorization": f"Bearer {new_token}"},
        json={"invite_code": invite_code},
    )
    assert join_response.status_code in (200, 201)

    # Verify ghost is now linked after join
    members_response2 = await async_client.get(
        f"/api/tenants/{tenant_id}/members",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert members_response2.status_code == 200
    members2 = members_response2.json()["items"]

    linked_member = next((m for m in members2 if m["phone"] == "5555555555"), None)
    assert linked_member is not None
    assert linked_member["name"] == "Real User"  # Now renamed
    assert linked_member["user_id"] is not None  # Now linked
