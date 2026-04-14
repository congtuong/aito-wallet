"""TDD tests for transfer tools.

These tests are written FIRST (TDD RED phase) to define the expected behavior.
"""
import uuid
import pytest
from app.tools.transfer_tools import create_transfer, list_transfers


@pytest.mark.asyncio
async def test_create_transfer_updates_both_balances(db_session):
    """Test that creating a transfer updates both sender and receiver balances."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    # Create tenant and members
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    sender = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    receiver = TenantMember(tenant_id=tenant.id, name="Bob", balance=-50000)
    db_session.add_all([sender, receiver])
    await db_session.flush()

    # Create transfer: Alice sends 50k to Bob
    result = await create_transfer(
        db_session,
        str(tenant.id),
        "Alice",
        "Bob",
        50000,
        "Payment for share of expenses",
        "Alice",
    )

    # Verify balances
    await db_session.refresh(sender)
    await db_session.refresh(receiver)

    assert sender.balance == 50000  # 100k - 50k
    assert receiver.balance == 0  # -50k + 50k
    assert "created" in result.lower()


@pytest.mark.asyncio
async def test_list_transfers_shows_all(db_session):
    """Test that list_transfers shows all transfers for a tenant."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    # Create tenant and members
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    sender = TenantMember(tenant_id=tenant.id, name="Alice", balance=200000)
    receiver = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([sender, receiver])
    await db_session.flush()

    # Create two transfers
    await create_transfer(
        db_session,
        str(tenant.id),
        "Alice",
        "Bob",
        50000,
        "First transfer",
        "Alice",
    )

    await create_transfer(
        db_session,
        str(tenant.id),
        "Alice",
        "Bob",
        30000,
        "Second transfer",
        "Alice",
    )

    # List transfers
    result = await list_transfers(db_session, str(tenant.id))
    assert "Alice" in result
    assert "Bob" in result
    assert "50,000" in result
    assert "30,000" in result
