import uuid
from tests.conftest import register_user_via_api
from datetime import datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.auth.errors import PinRequiredError
from courtpay.services.tenants.service import TenantService
from courtpay.shared.repository import SQLAlchemyRepository


@pytest.mark.asyncio
async def test_create_tenant_with_owner(db_session: AsyncSession, monkeypatch):
    """Creating a tenant should create the tenant and an owner member record."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(user.id, "My Badminton Club")

    assert tenant.id is not None
    assert tenant.name == "My Badminton Club"
    assert tenant.invite_code is not None
    assert len(tenant.invite_code) > 0

    # Verify owner member was created
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await member_repo.get_all(tenant_id=tenant.id, user_id=user.id)
    assert len(members) == 1
    assert members[0].role == "owner"
    assert members[0].user_id == user.id


@pytest.mark.asyncio
async def test_create_tenant_generates_invite_code(db_session: AsyncSession, monkeypatch):
    """Creating a tenant should generate a unique invite code."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="user@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="User",
    )

    tenant_service = TenantService(db_session)
    tenant1 = await tenant_service.create(user.id, "Tenant 1")
    tenant2 = await tenant_service.create(user.id, "Tenant 2")

    assert tenant1.invite_code != tenant2.invite_code
    # token_urlsafe(8) generates 11-character base64 strings
    assert len(tenant1.invite_code) == 11


@pytest.mark.asyncio
async def test_join_tenant_with_valid_code(db_session: AsyncSession, monkeypatch):
    """Users can join a tenant with a valid invite code."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="Owner",
    )
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="New User",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")

    member = await tenant_service.join(new_user.id, tenant.invite_code)

    assert member.id is not None
    assert member.tenant_id == tenant.id
    assert member.user_id == new_user.id
    assert member.role == "member"


@pytest.mark.asyncio
async def test_join_tenant_with_invalid_code_raises(db_session: AsyncSession, monkeypatch):
    """Joining with an invalid invite code should raise ValueError."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="user@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="User",
    )

    tenant_service = TenantService(db_session)

    with pytest.raises(ValueError, match="Invalid invite code"):
        await tenant_service.join(user.id, "invalid_code")


@pytest.mark.asyncio
async def test_join_tenant_already_member_raises(db_session: AsyncSession, monkeypatch):
    """Joining a tenant you're already a member of should raise ValueError."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="user@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="User",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(user.id, "My Club")

    with pytest.raises(ValueError, match="Already a member"):
        await tenant_service.join(user.id, tenant.invite_code)


@pytest.mark.asyncio
async def test_list_my_tenants(db_session: AsyncSession, monkeypatch):
    """Users can list all tenants they are members of."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="user@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="User",
    )
    other_user = await user_repo.create(
        id=uuid.uuid4(),
        email="other@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="Other User",
    )

    tenant_service = TenantService(db_session)
    tenant1 = await tenant_service.create(user.id, "Club 1")
    tenant2 = await tenant_service.create(other_user.id, "Club 2")
    await tenant_service.join(user.id, tenant2.invite_code)

    tenants = await tenant_service.list_for_user(user.id)

    assert len(tenants) == 2
    tenant_ids = {t.id for t in tenants}
    assert tenant1.id in tenant_ids
    assert tenant2.id in tenant_ids


@pytest.mark.asyncio
async def test_leave_tenant(db_session: AsyncSession, monkeypatch):
    """Members can leave a tenant."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="Owner",
    )
    member = await user_repo.create(
        id=uuid.uuid4(),
        email="member@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="Member",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")
    member_record = await tenant_service.join(member.id, tenant.invite_code)

    await tenant_service.leave(member_record.id, tenant.id)

    # Leaving archives the membership instead of deleting it: the ledger keeps
    # referencing this member, and a debtor must not erase their balance by
    # leaving (a hard delete set every FK to NULL, silently detaching debts).
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    retrieved = await member_repo.get_by_id(member_record.id)
    assert retrieved is not None
    assert retrieved.archived_at is not None


@pytest.mark.asyncio
async def test_delete_tenant_owner_only(db_session: AsyncSession, monkeypatch):
    """Only owners can delete tenants."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="Owner",
    )
    member = await user_repo.create(
        id=uuid.uuid4(),
        email="member@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="Member",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "My Club")

    # Get the owner's member record
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    owner_members = await member_repo.get_all(tenant_id=tenant.id, user_id=owner.id)
    owner_member_record = owner_members[0]

    member_record = await tenant_service.join(member.id, tenant.invite_code)

    # Non-owner trying to delete should raise
    with pytest.raises(ValueError, match="Only owner can delete"):
        await tenant_service.delete(tenant.id, member_record.id)

    # Owner can delete
    await tenant_service.delete(tenant.id, owner_member_record.id)

    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    retrieved = await tenant_repo.get_by_id(tenant.id)
    assert retrieved is None


@pytest.mark.asyncio
async def test_update_tenant_name(db_session: AsyncSession, monkeypatch):
    """Owners can update the tenant name."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner@example.com", # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret # pragma: allowlist secret
        name="Owner",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "Old Club Name")

    # Get the owner's member record
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    owner_members = await member_repo.get_all(tenant_id=tenant.id, user_id=owner.id)
    owner_member_id = owner_members[0].id

    updated = await tenant_service.update(tenant.id, "New Club Name", requester_member_id=owner_member_id)

    assert updated.name == "New Club Name"


@pytest.mark.asyncio
async def test_update_tenant_non_admin_fails(db_session: AsyncSession, monkeypatch):
    """Regular members cannot update the tenant name."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(id=uuid.uuid4(), email="owner@a.com", password_hash="h", name="O")
    member = await user_repo.create(id=uuid.uuid4(), email="member@a.com", password_hash="h", name="M")

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "Old Club Name")
    member_record = await tenant_service.join(member.id, tenant.invite_code)

    with pytest.raises(ValueError, match="Only admins or owners"):
        await tenant_service.update(tenant.id, "New Name", requester_member_id=member_record.id)


@pytest.mark.asyncio
async def test_update_tenant_endpoint(async_client: AsyncClient, monkeypatch):
    """PATCH /api/tenants/{id} updates the tenant name."""
    body = await register_user_via_api(async_client, email="owner@example.com", name="Owner", password="SecurePass123!", monkeypatch=monkeypatch)  # pragma: allowlist secret
    token = body["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Old Club Name"},
    )
    assert tenant_response.status_code == 201
    tenant_id = tenant_response.json()["id"]

    update_response = await async_client.patch(
        f"/api/tenants/{tenant_id}",
        headers=headers,
        json={"name": "New Club Name"},
    )

    assert update_response.status_code == 200
    assert update_response.json()["name"] == "New Club Name"


@pytest.mark.asyncio
async def test_owner_member_detail_includes_account_email(
    async_client: AsyncClient, db_session: AsyncSession, monkeypatch
):
    """Creating a tenant must copy the owner's account email onto the member row."""
    body = await register_user_via_api(
        async_client,
        email="owner-email-detail@example.com",
        name="Owner Email",
        password="SecurePass123!",  # pragma: allowlist secret
        monkeypatch=monkeypatch,
    )
    headers = {"Authorization": f"Bearer {body['token']}"}

    created = await async_client.post(
        "/api/tenants", headers=headers, json={"name": "Email Detail Club"}
    )
    assert created.status_code == 201, created.text
    tenant_id = created.json()["id"]

    me = await async_client.get(
        f"/api/tenants/{tenant_id}/members/me", headers=headers
    )
    assert me.status_code == 200, me.text
    member_id = me.json()["id"]

    detail = await async_client.get(
        f"/api/tenants/{tenant_id}/members/{member_id}", headers=headers
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["email"] == "owner-email-detail@example.com"

    # Existing rows created before the copy fix may have no member email;
    # the detail endpoint must fall back to the linked account's email.
    owner_row = await db_session.get(TenantMember, uuid.UUID(member_id))
    assert owner_row is not None
    owner_row.email = None
    await db_session.flush()

    fallback = await async_client.get(
        f"/api/tenants/{tenant_id}/members/{member_id}", headers=headers
    )
    assert fallback.status_code == 200, fallback.text
    assert fallback.json()["email"] == "owner-email-detail@example.com"


@pytest.mark.asyncio
async def test_join_tenant_with_pin(db_session: AsyncSession, monkeypatch):
    """Users must supply correct PIN if required by tenant."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(), email="owner_pin@example.com", password_hash="h", name="O"
    )
    new_user = await user_repo.create(
        id=uuid.uuid4(), email="new_pin@example.com", password_hash="h", name="N"
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "PIN Club")

    # Get owner's member record
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    owner_members = await member_repo.get_all(tenant_id=tenant.id, user_id=owner.id)
    owner_member_id = owner_members[0].id

    # Set PIN to 123456
    await tenant_service.set_pin(tenant.id, "123456", requester_member_id=owner_member_id)

    # Try to join without PIN - should raise PinRequiredError
    with pytest.raises(PinRequiredError, match="PIN is required"):
        await tenant_service.join(new_user.id, tenant.invite_code)

    # Try to join with wrong PIN - should raise ValueError
    with pytest.raises(ValueError, match="Invalid PIN"):
        await tenant_service.join(new_user.id, tenant.invite_code, pin="432112")

    # Join with correct PIN - should succeed
    member = await tenant_service.join(new_user.id, tenant.invite_code, pin="123456")
    assert member.user_id == new_user.id
    assert member.role == "member"

    # Remove PIN
    await tenant_service.remove_pin(tenant.id, requester_member_id=owner_member_id)

    # Now join without PIN for another user should succeed
    other_user = await user_repo.create(
        id=uuid.uuid4(), email="other_pin@example.com", password_hash="h", name="Other"
    )
    member2 = await tenant_service.join(other_user.id, tenant.invite_code)
    assert member2.user_id == other_user.id


@pytest.mark.asyncio
async def test_join_rate_limiter(monkeypatch):
    """Test the JoinRateLimiter class functionality."""
    from courtpay.services.cache.service import InMemoryCacheService
    from courtpay.services.tenants.rate_limit import JoinRateLimiter

    cache = InMemoryCacheService()
    limiter = JoinRateLimiter(cache)
    user_id = uuid.uuid4()

    # Make 10 failed attempts
    for i in range(10):
        allowed, remaining = await limiter.check_and_increment(user_id)
        assert allowed is True
        assert remaining == 10 - (i + 1)

    # 11th attempt should be blocked
    allowed, remaining = await limiter.check_and_increment(user_id)
    assert allowed is False
    assert remaining == 0

    # Resetting should allow attempts again
    await limiter.reset(user_id)
    allowed, remaining = await limiter.check_and_increment(user_id)
    assert allowed is True
    assert remaining == 9


@pytest.mark.asyncio
async def test_create_tenant_with_pin(db_session: AsyncSession, monkeypatch):
    """Creating a tenant with a PIN should save the hashed invite PIN."""
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email="owner_pin_direct@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Owner Direct",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(user.id, "Direct PIN Club", invite_pin="432112")

    assert tenant.id is not None
    assert tenant.invite_pin is not None
    assert tenant.invite_pin != "432112"  # must be hashed

    # Verify join requires this PIN
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new_joiner_direct@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Joiner",
    )
    with pytest.raises(PinRequiredError, match="PIN is required"):
        await tenant_service.join(new_user.id, tenant.invite_code)

    member = await tenant_service.join(new_user.id, tenant.invite_code, pin="432112")
    assert member.user_id == new_user.id


@pytest.mark.asyncio
async def test_create_tenant_with_pin_endpoint(async_client: AsyncClient, monkeypatch):
    """POST /api/tenants creates a tenant with an optional PIN."""
    body = await register_user_via_api(async_client, email="owner_api_pin@example.com", name="Owner API", password="SecurePass123!", monkeypatch=monkeypatch)  # pragma: allowlist secret
    token = body["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "API PIN Club", "pin": "999999"},
    )
    assert tenant_response.status_code == 201
    data = tenant_response.json()
    assert data["name"] == "API PIN Club"
    assert data["has_pin"] is True


@pytest.mark.asyncio
async def test_join_via_share_token_grants_membership(db_session: AsyncSession, monkeypatch):
    """A brand-new user can join a tenant by share_token + tenant_id, no invite_code."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner-share@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="Owner",
    )
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new-share@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="New User",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "Share Club")
    share_token = str(uuid.uuid4())
    tenant.share_token = share_token
    await db_session.flush()

    member = await tenant_service.join(
        new_user.id, share_token=share_token, tenant_id=tenant.id
    )

    assert member.user_id == new_user.id
    assert member.tenant_id == tenant.id
    assert member.role == "member"


@pytest.mark.asyncio
async def test_join_via_share_token_rejects_mismatched_token(db_session: AsyncSession, monkeypatch):
    """Constant-time compare: wrong share_token is rejected."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner-mismatch@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="Owner",
    )
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new-mismatch@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="New",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "Mismatch Club")
    correct = str(uuid.uuid4())
    tenant.share_token = correct
    await db_session.flush()

    with pytest.raises(ValueError, match="Invalid share token"):
        await tenant_service.join(
            new_user.id, share_token=str(uuid.uuid4()), tenant_id=tenant.id
        )


@pytest.mark.asyncio
async def test_join_via_share_token_rejects_wrong_tenant_id(db_session: AsyncSession, monkeypatch):
    """If share_token resolves to tenant_a but caller passes tenant_b, reject."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner_a = await user_repo.create(
        id=uuid.uuid4(),
        email="owner-a@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="OwnerA",
    )
    owner_b = await user_repo.create(
        id=uuid.uuid4(),
        email="owner-b@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="OwnerB",
    )
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new-cross@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="New",
    )

    svc = TenantService(db_session)
    tenant_a = await svc.create(owner_a.id, "Club A")
    tenant_b = await svc.create(owner_b.id, "Club B")
    shared_token = str(uuid.uuid4())
    tenant_a.share_token = shared_token
    await db_session.flush()

    # Wrong tenant_id: tenant_b has no share_token, so either "Tenant not
    # found" (when the row lacks the column) or "Invalid share token" (when
    # the row has an empty stored token) is acceptable. Both are safe.
    with pytest.raises(ValueError, match="Tenant not found|Invalid share token"):
        await svc.join(
            new_user.id,
            share_token=shared_token,
            tenant_id=tenant_b.id,
        )


@pytest.mark.asyncio
async def test_join_requires_invite_or_share_token(monkeypatch):
    """Both invite_code and share_token absent → ValueError before any DB hit."""
    svc = TenantService.__new__(TenantService)
    with pytest.raises(ValueError, match="invite_code or"):
        await svc.join(uuid.uuid4())


@pytest.mark.asyncio
async def test_join_via_share_token_after_refresh(db_session: AsyncSession, monkeypatch):
    """Regression: live DB (asyncpg) refreshes column attributes after flush,
    returning UUID objects even when set from a str. Without the str-coerce
    in service.join, hmac.compare_digest(UUID, str) raises TypeError → 500.
    This test simulates that refresh path explicitly."""
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email="owner-refresh@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="Owner",
    )
    new_user = await user_repo.create(
        id=uuid.uuid4(),
        email="new-refresh@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="New",
    )

    tenant_service = TenantService(db_session)
    tenant = await tenant_service.create(owner.id, "Refresh Club")
    share_token = str(uuid.uuid4())
    tenant.share_token = share_token
    await db_session.flush()
    # Crucial: refresh forces the read-back roundtrip that production
    # asyncpg runs implicitly. Without this, the in-memory attribute keeps
    # the str value and the test won't catch the live-DB bug.
    await db_session.refresh(tenant)

    member = await tenant_service.join(
        new_user.id, share_token=share_token, tenant_id=tenant.id
    )
    assert member.user_id == new_user.id
    assert member.role == "member"
