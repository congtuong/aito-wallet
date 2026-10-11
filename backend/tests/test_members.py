"""Tests for the post-ghost-deprecation member surface.

Phase 1 removed the ``POST /api/tenants/{id}/members`` endpoint and
the ``MemberService.add`` ghost-create path. New members now arrive via
the share-token join (``TenantService.join``), so this file exercises
that contract: the member row is created with a real ``user_id`` and
the list/update/remove operations still work.
"""
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.members.service import MemberService
from app.services.tenants.service import TenantService
from app.shared.repository import SQLAlchemyRepository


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
