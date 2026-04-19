"""TDD tests for transfer tools.

These tests are written FIRST (TDD RED phase) to define the expected behavior.
"""
import uuid
import pytest
from sqlalchemy import select
from app.tools.transfer_tools import create_transfer, list_transfers


@pytest.mark.asyncio
async def test_create_transfer_creates_completed_transfer(db_session):
    """Test that creating a transfer creates a completed member-to-member transfer."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.models.transfer import Transfer

    # Create tenant and members
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    sender = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    receiver = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([sender, receiver])
    await db_session.flush()

    # Create initial topup transfers to represent starting balances
    # Alice has 100k topup, Bob has 50k topup
    topup_alice = Transfer(
        tenant_id=tenant.id,
        from_member_id=None,
        to_member_id=sender.id,
        amount=100000,
        status="completed",
        source="manual",
        created_by=sender.id,
    )
    topup_bob = Transfer(
        tenant_id=tenant.id,
        from_member_id=None,
        to_member_id=receiver.id,
        amount=50000,
        status="completed",
        source="manual",
        created_by=receiver.id,
    )
    db_session.add_all([topup_alice, topup_bob])
    await db_session.flush()

    # Recalculate balances to apply transfers
    from app.services.balance import recalculate
    await recalculate(db_session, sender.id)
    await recalculate(db_session, receiver.id)
    await db_session.refresh(sender)
    await db_session.refresh(receiver)

    # Verify initial balances: Alice = 100k, Bob = 50k
    assert sender.balance == 100000
    assert receiver.balance == 50000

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

    # Verify transfer was created with status="completed"
    stmt = select(Transfer).where(
        Transfer.tenant_id == tenant.id,
        Transfer.from_member_id == sender.id,
        Transfer.to_member_id == receiver.id,
    )
    transfers = list((await db_session.execute(stmt)).scalars().all())
    assert len(transfers) == 1
    transfer = transfers[0]
    assert transfer.amount == 50000
    assert transfer.status == "completed"

    # Note: With the current balance formula, completed member-to-member transfers
    # are NOT counted in balance. So Alice's balance remains 100k and Bob's remains 50k.
    # The transfer is recorded but doesn't affect balance until it's part of a
    # settlement from a cash out (status="pending").
    await db_session.refresh(sender)
    await db_session.refresh(receiver)

    assert sender.balance == 100000  # Unchanged - completed transfers don't count
    assert receiver.balance == 50000  # Unchanged - completed transfers don't count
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

    sender = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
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
