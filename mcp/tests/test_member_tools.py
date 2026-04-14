"""TDD tests for member tools.

These tests are written FIRST (TDD RED phase) to define the expected behavior.
"""
import uuid
import pytest
from app.tools.member_tools import list_members, get_balance


@pytest.mark.asyncio
async def test_list_members_returns_empty_list_for_new_tenant(db_session):
    """Test that list_members returns empty list for tenant with no members."""
    result = await list_members(db_session, str(uuid.uuid4()))
    assert "No members found" in result


@pytest.mark.asyncio
async def test_list_members_returns_balances(db_session):
    """Test that list_members returns members with their balances."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.repositories.member_repo import MemberRepo

    # Create tenant
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    # Create members with different balances
    member1 = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=-50000)
    member3 = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([member1, member2, member3])
    await db_session.flush()

    # Test list_members
    result = await list_members(db_session, str(tenant.id))
    assert "Alice" in result
    assert "100,000" in result  # Positive balance formatted with commas
    assert "Bob" in result
    assert "50,000" in result  # Negative balance shows as debt
    assert "Charlie" in result
    assert "0" in result


@pytest.mark.asyncio
async def test_get_balance_returns_vnd_format(db_session):
    """Test that get_balance returns balance in VND format."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    # Create tenant and member
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=150000)
    db_session.add(member)
    await db_session.flush()

    # Test get_balance
    result = await get_balance(db_session, str(tenant.id), "Alice")
    assert "150,000 VND" in result


@pytest.mark.asyncio
async def test_get_balance_negative_shows_debt(db_session):
    """Test that negative balance shows as debt."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    # Create tenant and member with debt
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Bob", balance=-75000)
    db_session.add(member)
    await db_session.flush()

    # Test get_balance shows debt
    result = await get_balance(db_session, str(tenant.id), "Bob")
    assert "75,000 VND" in result
    assert "debt" in result.lower() or "owes" in result.lower()
