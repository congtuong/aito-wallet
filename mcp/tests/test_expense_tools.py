"""TDD tests for expense/cash_out tools.

These tests are written FIRST (TDD RED phase) to define expected behavior.
"""
import uuid
import pytest
from datetime import datetime, timezone
from sqlalchemy import select
from app.tools.expense_tools import create_expense, list_expenses, close_expense, validate_cash_out


@pytest.mark.asyncio
async def test_create_expense_equal_split(db_session):
    """Test creating an expense with equal split among participants."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    # Create tenant and members
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    member3 = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([payer, member2, member3])
    await db_session.flush()

    # Create expense with equal split: 150,000 / 3 = 50,000 each
    result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Court booking",
        "booking",
        150000,
        "equal",
        ["Alice", "Bob", "Charlie"],
    )

    assert "created" in result.lower()
    assert "150,000" in result


@pytest.mark.asyncio
async def test_create_expense_custom_split(db_session):
    """Test creating an expense with custom split amounts."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    # Create tenant and members
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([payer, member2])
    await db_session.flush()

    # Create expense with custom split: Alice 100k, Bob 50k
    result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Equipment",
        "equipment",
        150000,
        "custom",
        ["Alice", "Bob"],
        custom_splits={"Alice": 100000, "Bob": 50000},
    )

    assert "created" in result.lower()


@pytest.mark.asyncio
async def test_create_expense_percentage_split(db_session):
    """Test creating an expense with percentage split."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    # Create tenant and members
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    member3 = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([payer, member2, member3])
    await db_session.flush()

    # Create expense with percentage split: Alice 50%, Bob 30%, Charlie 20%
    result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Coaching",
        "coaching",
        100000,
        "percentage",
        ["Alice", "Bob", "Charlie"],
        custom_splits={"Alice": 50, "Bob": 30, "Charlie": 20},
    )

    assert "created" in result.lower()


@pytest.mark.asyncio
async def test_close_expense_creates_pending_settlement_transfers(db_session):
    """Test that closing an expense creates pending settlement transfers."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.models.transfer import Transfer
    from app.models.cash_out import CashOutLineItem, CashOutLineSplit
    from app.repositories.cash_out_repo import CashOutRepo

    # Create tenant and members
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([payer, member2])
    await db_session.flush()

    # Create expense: 60k total, Alice pays, equal split (30k each)
    cash_out = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Ministop",
        "ministop",
        60000,
        "equal",
        ["Alice", "Bob"],
    )

    # Get cash_out_id from result
    repo = CashOutRepo(db_session)
    cash_outs = await repo.list_by_tenant(tenant.id)
    cash_out = cash_outs[0]

    # Close expense with tenant_id
    await close_expense(db_session, str(cash_out.id), str(tenant.id))

    # Verify pending settlement transfer was created
    stmt = select(Transfer).where(Transfer.cash_out_id == cash_out.id)
    transfers = list((await db_session.execute(stmt)).scalars().all())

    assert len(transfers) == 1
    transfer = transfers[0]
    assert transfer.from_member_id == member2.id  # Bob owes Alice
    assert transfer.to_member_id == payer.id  # To Alice
    assert transfer.amount == 30000  # Bob's share
    assert transfer.status == "pending"  # Settlement is pending

    split = (
        await db_session.execute(
            select(CashOutLineSplit)
            .join(CashOutLineItem, CashOutLineItem.id == CashOutLineSplit.cash_out_line_item_id)
            .where(CashOutLineItem.cash_out_id == cash_out.id, CashOutLineSplit.member_id == member2.id)
        )
    ).scalar_one()
    assert transfer.split_id == split.id


@pytest.mark.asyncio
async def test_list_expenses_shows_all(db_session):
    """Test that list_expenses shows all expenses for a tenant."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    # Create tenant and members
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    db_session.add(payer)
    await db_session.flush()

    # Create two expenses
    await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Booking 1",
        "booking",
        50000,
        "equal",
        ["Alice"],
    )

    await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Ministop",
        "ministop",
        30000,
        "equal",
        ["Alice"],
    )

    # List expenses
    result = await list_expenses(db_session, str(tenant.id))
    assert "Booking 1" in result
    assert "Ministop" in result


@pytest.mark.asyncio
async def test_close_expense_with_wrong_tenant_id_returns_error(db_session):
    """Test that closing an expense with wrong tenant_id returns error."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.repositories.cash_out_repo import CashOutRepo

    # Create two tenants
    tenant1 = Tenant(name="Tenant 1", invite_code="TENANT1")
    tenant2 = Tenant(name="Tenant 2", invite_code="TENANT2")
    db_session.add_all([tenant1, tenant2])
    await db_session.flush()

    # Create members for tenant1
    payer = TenantMember(tenant_id=tenant1.id, name="Alice", balance=100000)
    member2 = TenantMember(tenant_id=tenant1.id, name="Bob", balance=0)
    db_session.add_all([payer, member2])
    await db_session.flush()

    # Create expense for tenant1
    await create_expense(
        db_session,
        str(tenant1.id),
        "Alice",
        "Alice",
        "Ministop",
        "ministop",
        60000,
        "equal",
        ["Alice", "Bob"],
    )

    # Get cash_out_id
    repo = CashOutRepo(db_session)
    cash_outs = await repo.list_by_tenant(tenant1.id)
    cash_out = cash_outs[0]

    # Try to close with tenant2's ID (wrong tenant)
    result = await close_expense(db_session, str(cash_out.id), str(tenant2.id))

    # Should return error
    assert "Error" in result
    assert "not found or access denied" in result.lower()

    # Verify expense is still open
    await db_session.refresh(cash_out)
    assert cash_out.status == "open"


@pytest.mark.asyncio
async def test_close_expense_with_correct_tenant_id_succeeds(db_session):
    """Test that closing an expense with correct tenant_id succeeds."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.repositories.cash_out_repo import CashOutRepo

    # Create tenant and members
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([payer, member2])
    await db_session.flush()

    # Create expense
    await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Ministop",
        "ministop",
        60000,
        "equal",
        ["Alice", "Bob"],
    )

    # Get cash_out_id
    repo = CashOutRepo(db_session)
    cash_outs = await repo.list_by_tenant(tenant.id)
    cash_out = cash_outs[0]

    # Close with correct tenant_id
    result = await close_expense(db_session, str(cash_out.id), str(tenant.id))

    # Should succeed
    assert "closed" in result.lower()
    assert "balances updated" in result.lower()


@pytest.mark.asyncio
async def test_create_multi_line_expense_assigns_members_per_line(db_session):
    """Line items can target different participant groups within one cash out."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
    from app.tools.expense_tools import create_multi_line_expense

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    charlie = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([alice, bob, charlie])
    await db_session.flush()

    result = await create_multi_line_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        [
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 90000,
                "participant_names": ["Alice", "Bob", "Charlie"],
            },
            {
                "description": "Drinks",
                "quantity": 2,
                "unit_price": 15000,
                "participant_names": ["Alice", "Bob"],
            },
        ],
        "equal",
        ["Alice", "Bob", "Charlie"],
        category="booking",
    )

    assert "Court" in result
    assert "Drinks" in result
    assert "120,000" in result

    cash_out = (
        await db_session.execute(select(CashOut).where(CashOut.tenant_id == tenant.id))
    ).scalar_one()
    line_items = list(
        (
            await db_session.execute(
                select(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out.id)
            )
        ).scalars()
    )
    assert len(line_items) == 2

    court_line = next(item for item in line_items if item.description == "Court")
    drinks_line = next(item for item in line_items if item.description == "Drinks")

    court_splits = list(
        (
            await db_session.execute(
                select(CashOutLineSplit).where(CashOutLineSplit.cash_out_line_item_id == court_line.id)
            )
        ).scalars()
    )
    drinks_splits = list(
        (
            await db_session.execute(
                select(CashOutLineSplit).where(CashOutLineSplit.cash_out_line_item_id == drinks_line.id)
            )
        ).scalars()
    )

    assert {split.member_id for split in court_splits} == {alice.id, bob.id, charlie.id}
    assert {split.member_id for split in drinks_splits} == {alice.id, bob.id}


@pytest.mark.asyncio
async def test_create_multi_line_expense_supports_custom_split_per_line(db_session):
    """A line item can define explicit member amounts."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
    from app.tools.expense_tools import create_multi_line_expense

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    charlie = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([alice, bob, charlie])
    await db_session.flush()

    result = await create_multi_line_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        [
            {
                "description": "Snacks",
                "quantity": 1,
                "unit_price": 120000,
                "participant_names": ["Alice", "Bob", "Charlie"],
                "split_type": "custom",
                "custom_splits": {"Alice": 20000, "Bob": 40000, "Charlie": 60000},
            }
        ],
        "equal",
        ["Alice", "Bob", "Charlie"],
        category="ministop",
    )

    assert "Snacks" in result
    assert "Alice: 20,000 VND" in result
    assert "Bob: 40,000 VND" in result
    assert "Charlie: 60,000 VND" in result

    cash_out = (
        await db_session.execute(select(CashOut).where(CashOut.tenant_id == tenant.id))
    ).scalar_one()
    line_item = (
        await db_session.execute(
            select(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out.id)
        )
    ).scalar_one()
    splits = list(
        (
            await db_session.execute(
                select(CashOutLineSplit).where(CashOutLineSplit.cash_out_line_item_id == line_item.id)
            )
        ).scalars()
    )
    shares = {split.member_id: split.share_amount for split in splits}

    assert shares == {alice.id: 20000, bob.id: 40000, charlie.id: 60000}


@pytest.mark.asyncio
async def test_create_multi_line_expense_supports_percentage_split_per_line(db_session):
    """A line item can define percentage-based member shares."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
    from app.tools.expense_tools import create_multi_line_expense

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    charlie = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([alice, bob, charlie])
    await db_session.flush()

    result = await create_multi_line_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        [
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 300000,
                "participant_names": ["Alice", "Bob", "Charlie"],
                "split_type": "percentage",
                "custom_splits": {"Alice": 50, "Bob": 30, "Charlie": 20},
            }
        ],
        "equal",
        ["Alice", "Bob", "Charlie"],
        category="booking",
    )

    assert "Alice: 150,000 VND" in result
    assert "Bob: 90,000 VND" in result
    assert "Charlie: 60,000 VND" in result

    cash_out = (
        await db_session.execute(select(CashOut).where(CashOut.tenant_id == tenant.id))
    ).scalar_one()
    line_item = (
        await db_session.execute(
            select(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out.id)
        )
    ).scalar_one()
    splits = list(
        (
            await db_session.execute(
                select(CashOutLineSplit).where(CashOutLineSplit.cash_out_line_item_id == line_item.id)
            )
        ).scalars()
    )
    shares = {split.member_id: split.share_amount for split in splits}

    assert shares == {alice.id: 150000, bob.id: 90000, charlie.id: 60000}


@pytest.mark.asyncio
async def test_validate_cash_out_reports_missing_members_and_computed_total(db_session):
    """Validation should surface missing members and compute totals from line items."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        participant_names=["Alice", "Bob", "Gina", "Kevin"],
        line_items=[
            {
                "description": "Court",
                "quantity": 2,
                "unit_price": 180000,
                "participant_names": ["Alice", "Bob", "Gina", "Kevin"],
            },
            {
                "description": "Shuttles",
                "quantity": 3,
                "unit_price": 95000,
                "participant_names": ["Alice", "Bob"],
            },
        ],
    )

    assert result["ok"] is False
    assert result["missing_members"] == ["Gina", "Kevin"]
    assert result["computed_total"] == 645000
    assert result["normalized_draft"]["total_amount"] == 645000
    assert result["normalized_draft"]["line_items"][0]["participant_names"] == [
        "Alice",
        "Bob",
        "Gina",
        "Kevin",
    ]


@pytest.mark.asyncio
async def test_validate_cash_out_rejects_invalid_custom_split(db_session):
    """Validation should catch custom split totals that do not match line total."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="equipment",
        split_type="custom",
        participant_names=["Alice", "Bob"],
        total_amount=150000,
        custom_splits={"Alice": 100000, "Bob": 40000},
    )

    assert result["ok"] is False
    assert result["missing_members"] == []
    assert any("custom split" in error.lower() for error in result["errors"])


@pytest.mark.asyncio
async def test_validate_cash_out_rejects_invalid_percentage_split(db_session):
    """Validation should catch percentage splits that do not sum to 100."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="coaching",
        split_type="percentage",
        participant_names=["Alice", "Bob"],
        total_amount=100000,
        custom_splits={"Alice": 70, "Bob": 20},
    )

    assert result["ok"] is False
    assert result["missing_members"] == []
    assert any("100" in error for error in result["errors"])
