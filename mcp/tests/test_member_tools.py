"""TDD tests for member tools — structured JSON responses."""
import uuid
import pytest
from courtpay_mcp.tools.member_tools import (
    list_members,
    get_balance,
    add_member,
    update_member,
    remove_member,
)


@pytest.mark.asyncio
async def test_list_members_empty_tenant(db_session):
    """list_members returns success with empty list for tenant with no members."""
    result = await list_members(db_session, str(uuid.uuid4()))

    assert result["success"] is True
    assert result["data"]["members"] == []


@pytest.mark.asyncio
async def test_list_members_returns_structured(db_session):
    """list_members returns {success, message, data: {members: [{id, name, balance, role}]}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    m1 = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    m2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=-50000)
    db_session.add_all([m1, m2])
    await db_session.flush()

    result = await list_members(db_session, str(tenant.id))

    assert result["success"] is True
    members = result["data"]["members"]
    assert len(members) == 2
    names = {m["name"] for m in members}
    assert names == {"Alice", "Bob"}
    alice = next(m for m in members if m["name"] == "Alice")
    assert alice["balance"] == 100000
    assert "id" in alice
    assert "role" in alice


@pytest.mark.asyncio
async def test_get_balance_positive(db_session):
    """get_balance returns {success, data: {id, name, balance}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=150000)
    db_session.add(member)
    await db_session.flush()

    result = await get_balance(db_session, str(tenant.id), "Alice")

    assert result["success"] is True
    assert result["data"]["name"] == "Alice"
    assert result["data"]["balance"] == 150000
    assert "id" in result["data"]


@pytest.mark.asyncio
async def test_get_balance_negative(db_session):
    """get_balance returns negative balance as-is (LLM interprets)."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Bob", balance=-75000)
    db_session.add(member)
    await db_session.flush()

    result = await get_balance(db_session, str(tenant.id), "Bob")

    assert result["success"] is True
    assert result["data"]["balance"] == -75000
    assert result["data"]["name"] == "Bob"


@pytest.mark.asyncio
async def test_get_balance_not_found(db_session):
    """get_balance raises ValueError for missing member."""
    from courtpay_mcp.models.tenant import Tenant

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    with pytest.raises(ValueError, match="not found"):
        await get_balance(db_session, str(tenant.id), "Ghost")


@pytest.mark.asyncio
async def test_get_balance_without_a_name_is_the_caller(db_session):
    """'số dư của mình' needs no name: identity comes from the request context.

    The caller may not know their own display name, and listing members just to
    find that row is how the balance turn picked list_members instead.
    """
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=-30000)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=30000)
    db_session.add_all([alice, bob])
    await db_session.flush()

    tenant_tok = tenant_id_var.set(str(tenant.id))
    member_tok = member_id_var.set(str(alice.id))
    try:
        for identifier in (None, "me", "tôi"):
            result = await get_balance(db_session, str(tenant.id), identifier)
            assert result["data"]["id"] == str(alice.id)
            assert result["data"]["balance"] == -30000
    finally:
        tenant_id_var.reset(tenant_tok)
        member_id_var.reset(member_tok)

    # A real name still resolves to that other member.
    other = await get_balance(db_session, str(tenant.id), "Bob")
    assert other["data"]["id"] == str(bob.id)


@pytest.mark.asyncio
async def test_add_member_returns_structured(db_session):
    """add_member returns {success, data: {id, name, balance, role}}."""
    from courtpay_mcp.models.tenant import Tenant

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    result = await add_member(
        db_session, str(tenant.id), "Alice", phone="+84900000001"
    )

    assert result["success"] is True
    assert result["data"]["name"] == "Alice"
    assert result["data"]["balance"] == 0
    assert "id" in result["data"]
    assert "role" in result["data"]


@pytest.mark.asyncio
async def test_add_member_with_phone(db_session):
    """add_member correctly stores the phone number."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from sqlalchemy import select

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    result = await add_member(db_session, str(tenant.id), "Alice", phone="0123456789")

    assert result["success"] is True

    # Verify in DB
    stmt = select(TenantMember).where(TenantMember.id == uuid.UUID(result["data"]["id"]))
    member = (await db_session.execute(stmt)).scalar_one()
    assert member.phone == "0123456789"


@pytest.mark.asyncio
async def test_add_member_with_email_only(db_session):
    """A member may be created with an email instead of a phone."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from sqlalchemy import select

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    result = await add_member(
        db_session, str(tenant.id), "Email Only", email="Only@Example.com"
    )

    assert result["success"] is True
    stmt = select(TenantMember).where(
        TenantMember.id == uuid.UUID(result["data"]["id"])
    )
    member = (await db_session.execute(stmt)).scalar_one()
    assert member.email == "only@example.com"
    assert member.phone is None


@pytest.mark.asyncio
async def test_add_member_requires_a_contact(db_session):
    from courtpay_mcp.models.tenant import Tenant

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    result = await add_member(db_session, str(tenant.id), "No Contact")

    assert result["success"] is False
    assert "phone number or email" in result["message"]


@pytest.mark.asyncio
async def test_add_member_duplicate(db_session):
    """add_member returns fail for duplicate name."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    db_session.add(
        TenantMember(
            tenant_id=tenant.id,
            name="Alice",
            phone="+84900000002",
            balance=0,
        )
    )
    await db_session.flush()

    result = await add_member(
        db_session, str(tenant.id), "Alice", phone="+84900000003"
    )

    assert result["success"] is False
    assert "already exists" in result["message"]


@pytest.mark.asyncio
async def test_update_member_name(db_session):
    """update_member returns {success, data: {id, name, role}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(member)
    await db_session.flush()

    result = await update_member(db_session, str(tenant.id), "Alice", name="Alice2")

    assert result["success"] is True
    assert result["data"]["name"] == "Alice2"
    assert result["data"]["id"] == str(member.id)


@pytest.mark.asyncio
async def test_update_member_phone(db_session):
    """update_member correctly updates the phone number."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0, phone="111")
    db_session.add(member)
    await db_session.flush()

    result = await update_member(db_session, str(tenant.id), "Alice", phone="222")

    assert result["success"] is True

    # Refresh from DB
    await db_session.refresh(member)
    assert member.phone == "222"


@pytest.mark.asyncio
async def test_update_member_no_changes(db_session):
    """update_member returns fail when no changes specified."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    db_session.add(TenantMember(tenant_id=tenant.id, name="Alice", balance=0))
    await db_session.flush()

    result = await update_member(db_session, str(tenant.id), "Alice")

    assert result["success"] is False
    assert "no changes" in result["message"].lower()


@pytest.mark.asyncio
async def test_remove_member_returns_structured(db_session):
    """remove_member returns {success, data: {id, name, removed}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0, role="member")
    db_session.add(member)
    await db_session.flush()

    result = await remove_member(db_session, str(tenant.id), "Alice")

    assert result["success"] is True
    assert result["data"]["name"] == "Alice"
    assert result["data"]["removed"] is True
    assert result["data"]["id"] == str(member.id)
    await db_session.refresh(member)
    assert member.archived_at is not None
    assert member.archived_reason == "user_requested"
    assert member.auth_version == 1
    from sqlalchemy import select
    from courtpay_mcp.models.activity_log import ActivityLog
    audit = (await db_session.execute(select(ActivityLog))).scalars().one()
    assert audit.action == "archived"
    assert audit.entity_id == member.id
    assert audit.changes["reason"] == "user_requested"


@pytest.mark.asyncio
async def test_remove_member_not_found(db_session):
    """remove_member raises ValueError for missing member."""
    from courtpay_mcp.models.tenant import Tenant

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    with pytest.raises(ValueError, match="not found"):
        await remove_member(db_session, str(tenant.id), "Ghost")


@pytest.mark.asyncio
async def test_list_members_search(db_session):
    """list_members filters by name search (case-insensitive partial)."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    db_session.add_all([
        TenantMember(tenant_id=tenant.id, name="Nguyen Van An", balance=0),
        TenantMember(tenant_id=tenant.id, name="Tran Thi Bich", balance=0),
        TenantMember(tenant_id=tenant.id, name="Le Van Anh", balance=0),
    ])
    await db_session.flush()

    # Search for "anh" should match "Anh" only (ILIKE %anh% doesn't match "An")
    result = await list_members(db_session, str(tenant.id), search="anh")
    assert result["success"] is True
    assert len(result["data"]["members"]) == 1
    assert result["data"]["members"][0]["name"] == "Le Van Anh"

    # Search for "Van An" should match both "Nguyen Van An" and "Le Van Anh"
    result = await list_members(db_session, str(tenant.id), search="Van An")
    assert len(result["data"]["members"]) == 2
    names = {m["name"] for m in result["data"]["members"]}
    assert names == {"Nguyen Van An", "Le Van Anh"}

    # Search for non-existent
    result = await list_members(db_session, str(tenant.id), search="zzz")
    assert len(result["data"]["members"]) == 0

@pytest.mark.asyncio
async def test_add_member_unauthorized(db_session):
    """add_member raises ValueError for non-admin requester."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    # Create a regular member
    member = TenantMember(tenant_id=tenant.id, name="Regular", role="member")
    db_session.add(member)
    await db_session.flush()

    with pytest.raises(ValueError, match="Access denied"):
        await add_member(db_session, str(tenant.id), "Alice", requester_member_id=str(member.id))


@pytest.mark.asyncio
async def test_update_member_unauthorized(db_session):
    """update_member raises ValueError for non-admin requester."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    # Create a regular member and a target
    requester = TenantMember(tenant_id=tenant.id, name="Regular", role="member")
    target = TenantMember(tenant_id=tenant.id, name="Target", role="member")
    db_session.add_all([requester, target])
    await db_session.flush()

    with pytest.raises(ValueError, match="Access denied"):
        await update_member(db_session, str(tenant.id), "Target", name="NewName", requester_member_id=str(requester.id))
