import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.members.service import MemberService
from app.services.tenants.service import TenantService
from app.shared.repository import SQLAlchemyRepository


@pytest.mark.asyncio
async def test_add_ghost_member(db_session: AsyncSession):
    """Adding a member without a user creates a ghost member."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(user.id, "My Club")

    member_service = MemberService(db_session)
    member = await member_service.add(
        tenant_id=tenant.id,
        name="Ghost Member",
        phone="0912345678",
        role="member",
    )

    assert member.id is not None
    assert member.tenant_id == tenant.id
    assert member.name == "Ghost Member"
    assert member.phone == "+84912345678"
    assert member.user_id is None  # Ghost member has no user_id
    assert member.role == "member"


@pytest.mark.asyncio
async def test_add_member_duplicate_phone_raises(db_session: AsyncSession):
    """Adding a member with a duplicate phone should raise ValueError."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(user.id, "My Club")

    member_service = MemberService(db_session)
    await member_service.add(
        tenant_id=tenant.id,
        name="Member One",
        phone="0912345678",
        role="member",
    )

    with pytest.raises(ValueError, match="Phone number already registered"):
        await member_service.add(
            tenant_id=tenant.id,
            name="Member Two",
            phone="0912345678",
            role="member",
        )


@pytest.mark.asyncio
async def test_list_members_with_balances(db_session: AsyncSession):
    """Listing members should include their balances."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(user.id, "My Club")

    member_service = MemberService(db_session)
    await member_service.add(
        tenant_id=tenant.id,
        name="Member One",
        phone="0911111111",
        role="member",
    )
    await member_service.add(
        tenant_id=tenant.id,
        name="Member Two",
        phone="0922222222",
        role="member",
    )

    members, total = await member_service.list(tenant.id)

    assert len(members) == 3  # Owner + 2 added members
    assert total == 3
    member_names = {m.name for m in members}
    assert "Member One" in member_names
    assert "Member Two" in member_names
    # All members should have balance attribute
    for m in members:
        assert hasattr(m, "balance")
        assert m.balance == 0


@pytest.mark.asyncio
async def test_edit_member_name(db_session: AsyncSession):
    """Editing a member should update their details."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(user.id, "My Club")

    member_service = MemberService(db_session)
    member = await member_service.add(
        tenant_id=tenant.id,
        name="Original Name",
        phone="0912345678",
        role="member",
    )

    updated = await member_service.update(tenant.id, member.id, name="Updated Name")

    assert updated.name == "Updated Name"
    assert updated.phone == "+84912345678"  # Phone unchanged


@pytest.mark.asyncio
async def test_remove_member(db_session: AsyncSession):
    """Removing a member soft-deletes (archive) — the row is preserved
    with ``archived_at`` set so historical transfers / events still resolve."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(user.id, "My Club")

    member_service = MemberService(db_session)
    member = await member_service.add(
        tenant_id=tenant.id,
        name="To Remove",
        phone="0912345678",
        role="member",
    )

    await member_service.remove(tenant.id, member.id)

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    retrieved = await member_repo.get_by_id(member.id)
    assert retrieved is not None
    assert retrieved.archived_at is not None
    # Soft-deleted members are excluded from the default list.
    active_members, _ = await member_service.list(tenant.id)
    assert member.id not in {m.id for m in active_members}


@pytest.mark.asyncio
async def test_edit_member_requires_matching_tenant(db_session: AsyncSession):
    """Editing a member should fail when the tenant does not own that member."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")
    other_tenant = Tenant(id=uuid.uuid4(), name="Other Club", invite_code="other123")
    db_session.add(other_tenant)
    await db_session.flush()

    member_service = MemberService(db_session)
    member = await member_service.add(
        tenant_id=tenant.id,
        name="Original Name",
        phone="0912345678",
        role="member",
    )

    with pytest.raises(ValueError, match="Member not found"):
        await member_service.update(other_tenant.id, member.id, name="Updated Name")


@pytest.mark.asyncio
async def test_remove_member_requires_matching_tenant(db_session: AsyncSession):
    """Removing a member should fail when the tenant does not own that member."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")
    other_tenant = Tenant(id=uuid.uuid4(), name="Other Club", invite_code="other123")
    db_session.add(other_tenant)
    await db_session.flush()

    member_service = MemberService(db_session)
    member = await member_service.add(
        tenant_id=tenant.id,
        name="To Remove",
        phone="0912345678",
        role="member",
    )

    with pytest.raises(ValueError, match="Member not found"):
        await member_service.remove(other_tenant.id, member.id)


@pytest.mark.asyncio
async def test_auto_link_ghost_on_register(db_session: AsyncSession):
    """When a user registers, ghost members with matching phone should be linked."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com",
        password_hash="hash",
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")

    member_service = MemberService(db_session)
    ghost = await member_service.add(
        tenant_id=tenant.id,
        name="Ghost",
        phone="0912345678",
        role="member",
    )

    assert ghost.user_id is None

    # Create a new user with matching phone
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new@example.com",
        password_hash="hash",
        name="New User",
    )
    # Simulate updating the user's phone
    await user_repo.update(new_user.id, phone="0912345678")

    # Auto-link ghost members
    await member_service.auto_link_ghost(new_user.id, "0912345678", new_user.name)

    # Verify ghost member is now linked
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    linked_member = await member_repo.get_by_id(ghost.id)
    assert linked_member.user_id == new_user.id
