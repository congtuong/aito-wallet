"""TDD tests for expense/cash_out tools.

These tests are written FIRST (TDD RED phase) to define expected behavior.
All tools return structured dict envelopes via ok()/fail() helpers:
    {"success": True/False, "message": "...", "data": {...} | None}
"""

import uuid
from unittest.mock import patch

import pytest

from tests.conftest import make_db_override
from datetime import datetime, timezone
from sqlalchemy import select, update
from courtpay_mcp.tools.expense_tools import (
    create_expense,
    create_multi_line_expense,
    list_expenses,
    close_expense,
    get_expense_detail,
    update_expense,
    cancel_expense,
    delete_expense,
    update_expense_payer,
    validate_cash_out,
)


# ---------------------------------------------------------------------------
# create_expense
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_expense_equal_split(db_session):
    """Test creating an expense with equal split among participants."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    member3 = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([payer, member2, member3])
    await db_session.flush()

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

    # Structured response assertions
    assert result["success"] is True
    assert "created" in result["message"].lower()
    assert result["data"]["total_amount"] == 150000
    assert result["data"]["title"] == "Court booking"
    assert result["data"]["category"] == "booking"
    assert result["data"]["status"] == "pending_approval"
    assert result["data"]["paid_by_name"] == "Alice"
    assert isinstance(result["data"]["cash_out_id"], str)
    # Verify shares have all three members
    share_names = {s["name"] for s in result["data"]["shares"]}
    assert share_names == {"Alice", "Bob", "Charlie"}
    # Equal split: 150000 / 3 = 50000 each
    for share in result["data"]["shares"]:
        assert share["amount"] == 50000


@pytest.mark.asyncio
async def test_create_expense_custom_split(db_session):
    """Test creating an expense with custom split amounts."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([payer, member2])
    await db_session.flush()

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

    assert result["success"] is True
    assert "created" in result["message"].lower()
    assert result["data"]["total_amount"] == 150000
    shares_by_name = {s["name"]: s["amount"] for s in result["data"]["shares"]}
    assert shares_by_name == {"Alice": 100000, "Bob": 50000}


@pytest.mark.asyncio
async def test_create_expense_percentage_split(db_session):
    """Test creating an expense with percentage split."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    member3 = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([payer, member2, member3])
    await db_session.flush()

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

    assert result["success"] is True
    assert "created" in result["message"].lower()
    assert result["data"]["total_amount"] == 100000
    shares_by_name = {s["name"]: s["amount"] for s in result["data"]["shares"]}
    assert shares_by_name == {"Alice": 50000, "Bob": 30000, "Charlie": 20000}


# ---------------------------------------------------------------------------
# create_multi_line_expense
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_multi_line_expense_assigns_members_per_line(db_session):
    """Line items can target different participant groups within one cash out."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit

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

    # Structured response assertions
    assert result["success"] is True
    assert "created" in result["message"].lower()
    assert result["data"]["total_amount"] == 120000
    assert result["data"]["status"] == "pending_approval"
    assert result["data"]["paid_by_name"] == "Alice"
    assert isinstance(result["data"]["cash_out_id"], str)

    # Verify shares are present
    share_names = {s["name"] for s in result["data"]["shares"]}
    assert "Alice" in share_names
    assert "Bob" in share_names
    assert "Charlie" in share_names

    # Verify DB state
    cash_out = (
        await db_session.execute(select(CashOut).where(CashOut.tenant_id == tenant.id))
    ).scalar_one()
    line_items = list(
        (
            await db_session.execute(
                select(CashOutLineItem).where(
                    CashOutLineItem.cash_out_id == cash_out.id
                )
            )
        ).scalars()
    )
    assert len(line_items) == 2

    court_line = next(item for item in line_items if item.description == "Court")
    drinks_line = next(item for item in line_items if item.description == "Drinks")

    court_splits = list(
        (
            await db_session.execute(
                select(CashOutLineSplit).where(
                    CashOutLineSplit.cash_out_line_item_id == court_line.id
                )
            )
        ).scalars()
    )
    drinks_splits = list(
        (
            await db_session.execute(
                select(CashOutLineSplit).where(
                    CashOutLineSplit.cash_out_line_item_id == drinks_line.id
                )
            )
        ).scalars()
    )

    assert {split.member_id for split in court_splits} == {alice.id, bob.id, charlie.id}
    assert {split.member_id for split in drinks_splits} == {alice.id, bob.id}


@pytest.mark.asyncio
async def test_create_multi_line_expense_supports_custom_split_per_line(db_session):
    """A line item can define explicit member amounts."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit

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

    # Structured response assertions
    assert result["success"] is True
    assert result["data"]["total_amount"] == 120000
    shares_by_name = {s["name"]: s["amount"] for s in result["data"]["shares"]}
    assert shares_by_name == {"Alice": 20000, "Bob": 40000, "Charlie": 60000}

    # Verify DB state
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
                select(CashOutLineSplit).where(
                    CashOutLineSplit.cash_out_line_item_id == line_item.id
                )
            )
        ).scalars()
    )
    shares = {split.member_id: split.share_amount for split in splits}

    assert shares == {alice.id: 20000, bob.id: 40000, charlie.id: 60000}


@pytest.mark.asyncio
async def test_list_expenses_filter_by_status(db_session):
    """list_expenses filters by status."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.cash_out import CashOut

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(member)
    await db_session.flush()

    # Create one open and one closed expense
    open_co = CashOut(
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Open expense",
        category="booking",
        total_amount=50000,
        status="open",
    )
    closed_co = CashOut(
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Closed expense",
        category="shuttlecock",
        total_amount=30000,
        status="closed",
    )
    cancelled_co = CashOut(
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Cancelled expense",
        category="court",
        total_amount=80000,
        status="cancelled",
    )
    db_session.add_all([open_co, closed_co, cancelled_co])
    await db_session.flush()

    # Filter by open
    result = await list_expenses(db_session, str(tenant.id), status="open")
    assert result["success"] is True
    assert len(result["data"]["expenses"]) == 1
    assert result["data"]["expenses"][0]["title"] == "Open expense"

    # Filter by closed
    result = await list_expenses(db_session, str(tenant.id), status="closed")
    assert len(result["data"]["expenses"]) == 1
    assert result["data"]["expenses"][0]["title"] == "Closed expense"

    # No filter: cancelled expenses are records, not spending, so they stay
    # out unless the caller asks for that status.
    unfiltered = await list_expenses(db_session, str(tenant.id))
    titles = [e["title"] for e in unfiltered["data"]["expenses"]]
    assert "Cancelled expense" not in titles
    explicit = await list_expenses(db_session, str(tenant.id), status="cancelled")
    assert [e["title"] for e in explicit["data"]["expenses"]] == ["Cancelled expense"]


@pytest.mark.asyncio
async def test_list_expenses_filter_by_category(db_session):
    """list_expenses filters by category."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.cash_out import CashOut

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(member)
    await db_session.flush()

    co1 = CashOut(
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Court booking",
        category="booking",
        total_amount=50000,
        status="open",
    )
    co2 = CashOut(
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Shuttles",
        category="shuttlecock",
        total_amount=30000,
        status="open",
    )
    db_session.add_all([co1, co2])
    await db_session.flush()

    result = await list_expenses(db_session, str(tenant.id), category="booking")
    assert result["success"] is True
    assert len(result["data"]["expenses"]) == 1
    assert result["data"]["expenses"][0]["category"] == "booking"


@pytest.mark.asyncio
async def test_list_expenses_filter_by_title_search(db_session):
    """list_expenses filters by title with case-insensitive partial match."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.cash_out import CashOut

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(member)
    await db_session.flush()

    co1 = CashOut(
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Sân Revive thứ 7",
        category="booking",
        total_amount=50000,
        status="open",
    )
    co2 = CashOut(
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Cầu lông Yonex",
        category="shuttlecock",
        total_amount=30000,
        status="open",
    )
    db_session.add_all([co1, co2])
    await db_session.flush()

    result = await list_expenses(db_session, str(tenant.id), title_search="revive")
    assert result["success"] is True
    assert len(result["data"]["expenses"]) == 1
    assert "Revive" in result["data"]["expenses"][0]["title"]


@pytest.mark.asyncio
async def test_create_multi_line_expense_supports_percentage_split_per_line(db_session):
    """A line item can define percentage-based member shares."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit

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

    # Structured response assertions
    assert result["success"] is True
    assert result["data"]["total_amount"] == 300000
    shares_by_name = {s["name"]: s["amount"] for s in result["data"]["shares"]}
    assert shares_by_name == {"Alice": 150000, "Bob": 90000, "Charlie": 60000}

    # Verify DB state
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
                select(CashOutLineSplit).where(
                    CashOutLineSplit.cash_out_line_item_id == line_item.id
                )
            )
        ).scalars()
    )
    shares = {split.member_id: split.share_amount for split in splits}

    assert shares == {alice.id: 150000, bob.id: 90000, charlie.id: 60000}


# ---------------------------------------------------------------------------
# close_expense
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_close_expense_creates_pending_settlement_transfers(db_session):
    """Test that closing an expense creates pending settlement transfers."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.models.cash_out import CashOutLineItem, CashOutLineSplit
    from courtpay_mcp.repositories.cash_out_repo import CashOutRepo

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    owner = TenantMember(tenant_id=tenant.id, name="Owner", role="owner", balance=0)
    db_session.add_all([payer, member2, owner])
    await db_session.flush()
    tenant_id = tenant.id
    payer_id, member2_id, owner_id = payer.id, member2.id, owner.id

    create_result = await create_expense(
        db_session,
        str(tenant_id),
        "Alice",
        "Alice",
        "Ministop",
        "ministop",
        60000,
        "equal",
        ["Alice", "Bob"],
    )

    cash_out_id = create_result["data"]["cash_out_id"]

    # A non-voting payer cannot force-close; an owner override can.
    with pytest.raises(ValueError, match="requires 2 participant approval"):
        await close_expense(
            db_session, cash_out_id, str(tenant_id), requester_member_id=str(payer_id)
        )
    result = await close_expense(
        db_session, cash_out_id, str(tenant_id), requester_member_id=str(owner_id)
    )

    assert result["success"] is True
    assert "closed" in result["message"].lower()
    assert result["data"]["cash_out_id"] == cash_out_id
    assert result["data"]["status"] == "closed"
    # Should have one transfer: Bob -> Alice for 30000
    assert len(result["data"]["transfers"]) == 1
    t = result["data"]["transfers"][0]
    assert t["from_name"] == "Bob"
    assert t["to_name"] == "Alice"
    assert t["amount"] == 30000

    # Verify DB state
    cash_out_uuid = uuid.UUID(cash_out_id)
    stmt = select(Transfer).where(Transfer.cash_out_id == cash_out_uuid)
    transfers = list((await db_session.execute(stmt)).scalars().all())

    assert len(transfers) == 1
    transfer = transfers[0]
    assert transfer.from_member_id == member2_id
    assert transfer.to_member_id == payer_id
    assert transfer.amount == 30000
    assert transfer.status == "pending"


@pytest.mark.asyncio
async def test_close_expense_with_wrong_tenant_id_raises_error(db_session):
    """Test that closing an expense with wrong tenant_id raises ValueError."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant1 = Tenant(name="Tenant 1", invite_code="TENANT1")
    tenant2 = Tenant(name="Tenant 2", invite_code="TENANT2")
    db_session.add_all([tenant1, tenant2])
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant1.id, name="Alice", balance=100000)
    member2 = TenantMember(tenant_id=tenant1.id, name="Bob", balance=0)
    db_session.add_all([payer, member2])
    await db_session.flush()

    create_result = await create_expense(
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

    cash_out_id = create_result["data"]["cash_out_id"]

    # close_expense now raises ValueError instead of returning error string
    with pytest.raises(ValueError, match="not found or access denied"):
        await close_expense(db_session, cash_out_id, str(tenant2.id))


@pytest.mark.asyncio
async def test_close_expense_with_correct_tenant_id_succeeds(db_session):
    """Test that closing an expense with correct tenant_id succeeds."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    member2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    owner = TenantMember(tenant_id=tenant.id, name="Owner", role="owner", balance=0)
    db_session.add_all([payer, member2, owner])
    await db_session.flush()
    owner_id = owner.id

    create_result = await create_expense(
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

    cash_out_id = create_result["data"]["cash_out_id"]

    result = await close_expense(
        db_session, cash_out_id, str(tenant.id), requester_member_id=str(owner_id)
    )

    assert result["success"] is True
    assert "closed" in result["message"].lower()
    assert result["data"]["status"] == "closed"


# ---------------------------------------------------------------------------
# list_expenses
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_expenses_shows_all(db_session):
    """Test that list_expenses shows all expenses for a tenant."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    db_session.add(payer)
    await db_session.flush()

    r1 = await create_expense(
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
    r2 = await create_expense(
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

    result = await list_expenses(db_session, str(tenant.id))

    # Structured response assertions
    assert result["success"] is True
    assert "2" in result["message"]
    assert len(result["data"]["expenses"]) == 2

    expense_titles = {e["title"] for e in result["data"]["expenses"]}
    assert expense_titles == {"Booking 1", "Ministop"}

    # Each expense should have required fields
    for expense in result["data"]["expenses"]:
        assert isinstance(expense["id"], str)
        assert isinstance(expense["title"], str)
        assert isinstance(expense["category"], str)
        assert isinstance(expense["total_amount"], int)
        assert isinstance(expense["status"], str)
        assert expense["paid_by_name"] == "Alice"
        # The timestamp is what answers "the latest expense".
        assert expense["created_at"]
        datetime.fromisoformat(expense["created_at"])


@pytest.mark.asyncio
async def test_list_expenses_empty(db_session):
    """Test that list_expenses returns empty list when no expenses exist."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    result = await list_expenses(db_session, str(tenant.id))

    assert result["success"] is True
    assert result["data"]["expenses"] == []


# ---------------------------------------------------------------------------
# get_expense_detail
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_expense_detail_returns_structure(db_session):
    """Test that get_expense_detail returns structured data."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    create_result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Test Expense",
        "booking",
        80000,
        "equal",
        ["Alice", "Bob"],
    )

    cash_out_id = create_result["data"]["cash_out_id"]

    result = await get_expense_detail(db_session, str(tenant.id), cash_out_id)

    assert result["success"] is True
    assert result["data"]["id"] == cash_out_id
    assert result["data"]["title"] == "Test Expense"
    assert result["data"]["category"] == "booking"
    assert result["data"]["total_amount"] == 80000
    assert result["data"]["status"] == "pending_approval"
    assert result["data"]["paid_by_name"] == "Alice"
    assert result["data"]["created_by_name"] == "Alice"

    # Shares should be present
    assert len(result["data"]["shares"]) == 2
    shares_by_name = {s["name"]: s["amount"] for s in result["data"]["shares"]}
    assert shares_by_name == {"Alice": 40000, "Bob": 40000}

    # Line items should be present
    assert len(result["data"]["line_items"]) >= 1


# ---------------------------------------------------------------------------
# update_expense
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_expense_returns_structure(db_session):
    """Test that update_expense returns structured data."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    create_result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Original Title",
        "booking",
        50000,
        "equal",
        ["Alice", "Bob"],
    )

    cash_out_id = create_result["data"]["cash_out_id"]

    result = await update_expense(
        db_session,
        str(tenant.id),
        cash_out_id,
        title="Updated Title",
        category="ministop",
        notes="New notes",
    )

    assert result["success"] is True
    assert "updated" in result["message"].lower()
    assert result["data"]["cash_out_id"] == cash_out_id
    assert result["data"]["title"] == "Updated Title"
    assert result["data"]["category"] == "ministop"
    assert result["data"]["notes"] == "New notes"


@pytest.mark.asyncio
async def test_update_expense_no_changes_returns_fail(db_session):
    """Test that update_expense with no changes returns a failure envelope."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    create_result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Title",
        "booking",
        50000,
        "equal",
        ["Alice", "Bob"],
    )

    cash_out_id = create_result["data"]["cash_out_id"]

    result = await update_expense(
        db_session,
        str(tenant.id),
        cash_out_id,
    )

    assert result["success"] is False
    assert "no changes" in result["message"].lower()


# ---------------------------------------------------------------------------
# update_expense_payer
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_expense_payer_returns_structure(db_session):
    """Test that update_expense_payer returns structured data."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    create_result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Test Expense",
        "booking",
        50000,
        "equal",
        ["Alice", "Bob"],
    )

    cash_out_id = create_result["data"]["cash_out_id"]

    result = await update_expense_payer(
        db_session,
        str(tenant.id),
        cash_out_id,
        "Bob",
    )

    assert result["success"] is True
    assert "payer" in result["message"].lower()
    assert result["data"]["cash_out_id"] == cash_out_id
    assert result["data"]["new_paid_by_name"] == "Bob"


# ---------------------------------------------------------------------------
# cancel_expense
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cancel_expense_returns_structure(db_session):
    """Test that cancel_expense returns structured data."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    owner = TenantMember(tenant_id=tenant.id, name="Owner", role="owner", balance=0)
    db_session.add_all([alice, bob, owner])
    await db_session.flush()
    owner_id = owner.id

    create_result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Test Expense",
        "booking",
        60000,
        "equal",
        ["Alice", "Bob"],
    )

    cash_out_id = create_result["data"]["cash_out_id"]
    await close_expense(
        db_session, cash_out_id, str(tenant.id), requester_member_id=str(owner_id)
    )

    result = await cancel_expense(
        db_session, str(tenant.id), cash_out_id, requester_member_id=str(owner_id)
    )

    assert result["success"] is True
    assert "cancelled" in result["message"].lower()
    assert result["data"]["cash_out_id"] == cash_out_id
    assert result["data"]["status"] == "cancelled"


# ---------------------------------------------------------------------------
# delete_expense
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delete_expense_returns_structure(db_session):
    """Test that delete_expense returns structured data."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.repositories.cash_out_repo import CashOutRepo

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    create_result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Test Expense",
        "booking",
        50000,
        "equal",
        ["Alice", "Bob"],
    )

    cash_out_id = create_result["data"]["cash_out_id"]

    result = await delete_expense(db_session, str(tenant.id), cash_out_id)

    assert result["success"] is True
    assert "deleted" in result["message"].lower()
    assert result["data"]["cash_out_id"] == cash_out_id
    assert result["data"]["deleted"] is True

    # Verify DB state -- expense is gone
    repo = CashOutRepo(db_session)
    cash_outs = await repo.list_by_tenant(tenant.id)
    assert len(cash_outs) == 0


# ---------------------------------------------------------------------------
# validate_cash_out (unchanged -- already returns dict)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_validate_cash_out_reports_missing_members_and_computed_total(db_session):
    """Validation should surface missing members and compute totals from line items."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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
async def test_validate_cash_out_prefers_final_payable_amount_over_line_item_subtotal(
    db_session,
):
    """Validation should preserve final payable amount when receipt line subtotal is higher due to discount."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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
        participant_names=["Alice", "Bob"],
        title="Discounted court bill",
        total_amount=100000,
        line_items=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 120000,
                "participant_names": ["Alice", "Bob"],
            }
        ],
        notes="Subtotal 120k, discount 20k, final payable 100k",
    )

    assert result["ok"] is True
    assert result["errors"] == []
    assert result["missing_members"] == []
    assert result["normalized_draft"]["line_items"][0]["amount"] == 120000
    assert result["normalized_draft"]["total_amount"] == 100000
    assert result["shares"] == []
    assert result["line_item_shares"] == []
    assert any("Preview shares withheld" in warning for warning in result["warnings"])


@pytest.mark.asyncio
async def test_validate_cash_out_prefers_final_payable_with_thanh_toan_discount_context(
    db_session,
):
    """Validation should prefer final payable for discounted receipts using Vietnamese payment wording."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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
        participant_names=["Alice", "Bob"],
        title="Discounted court bill",
        total_amount=100000,
        line_items=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 120000,
                "participant_names": ["Alice", "Bob"],
            }
        ],
        notes="Tạm tính 120k, giảm giá 20k, thanh toán 100k",
    )

    assert result["ok"] is True
    assert result["normalized_draft"]["total_amount"] == 100000
    assert result["computed_total"] == 100000
    assert result["warnings"]
    assert result["shares"] == []
    assert result["line_item_shares"] == []
    assert any("Preview shares withheld" in warning for warning in result["warnings"])


@pytest.mark.asyncio
async def test_validate_cash_out_prefers_final_payable_with_vat_context(
    db_session,
):
    """Validation should prefer final payable when receipt shows VAT/service adjustment plus explicit payable row."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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
        participant_names=["Alice", "Bob"],
        title="Court bill",
        total_amount=110000,
        line_items=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 100000,
                "participant_names": ["Alice", "Bob"],
            }
        ],
        notes="Tạm tính 100k, VAT 10k, phải trả 110k",
    )

    assert result["ok"] is True
    assert result["normalized_draft"]["total_amount"] == 110000
    assert result["computed_total"] == 110000
    assert result["warnings"]
    assert result["shares"] == []
    assert result["line_item_shares"] == []
    assert any("Preview shares withheld" in warning for warning in result["warnings"])


@pytest.mark.asyncio
async def test_validate_cash_out_prefers_final_payable_with_vat_thanh_toan_context(
    db_session,
):
    """Validation should prefer final payable for VAT-adjusted receipts using Vietnamese payable wording with amounts."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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
        participant_names=["Alice", "Bob"],
        title="Court bill",
        total_amount=110000,
        line_items=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 100000,
                "participant_names": ["Alice", "Bob"],
            }
        ],
        notes="VAT 10k, thanh toán 110k",
    )

    assert result["ok"] is True
    assert result["normalized_draft"]["total_amount"] == 110000
    assert result["computed_total"] == 110000
    assert result["warnings"]
    assert result["shares"] == []
    assert result["line_item_shares"] == []
    assert any("Preview shares withheld" in warning for warning in result["warnings"])


@pytest.mark.asyncio
async def test_validate_cash_out_keeps_line_item_subtotal_without_explicit_discount_context(
    db_session,
):
    """Validation should keep line-item total when notes do not clearly indicate discount/payable override."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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
        participant_names=["Alice", "Bob"],
        title="Court payment",
        total_amount=100000,
        line_items=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 120000,
                "participant_names": ["Alice", "Bob"],
            }
        ],
        notes="Thanh toán sân có VAT",
    )

    assert result["ok"] is True
    assert result["normalized_draft"]["total_amount"] == 120000
    assert result["computed_total"] == 120000
    # The line-item total is what gets written, so the ignored 100.000đ must
    # be reported instead of disappearing.
    assert any("100,000" in warning and "120,000" in warning for warning in result["warnings"])
    assert {s["name"]: s["amount"] for s in result["shares"]} == {
        "Alice": 60000,
        "Bob": 60000,
    }
    assert result["line_item_shares"][0]["shares"] == [
        {"name": "Alice", "amount": 60000},
        {"name": "Bob", "amount": 60000},
    ]


@pytest.mark.asyncio
async def test_validate_cash_out_keeps_line_item_subtotal_when_thanh_toan_is_not_payable_row(
    db_session,
):
    """Validation should not override subtotal when 'thanh toán' is generic text, not a payable amount row."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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
        participant_names=["Alice", "Bob"],
        title="Court payment",
        total_amount=100000,
        line_items=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 120000,
                "participant_names": ["Alice", "Bob"],
            }
        ],
        notes="VAT 10k, thanh toán sân 2",
    )

    assert result["ok"] is True
    assert result["normalized_draft"]["total_amount"] == 120000
    assert result["computed_total"] == 120000
    # The line-item total is what gets written, so the ignored 100.000đ must
    # be reported instead of disappearing.
    assert any("100,000" in warning and "120,000" in warning for warning in result["warnings"])
    assert {s["name"]: s["amount"] for s in result["shares"]} == {
        "Alice": 60000,
        "Bob": 60000,
    }
    assert result["line_item_shares"][0]["shares"] == [
        {"name": "Alice", "amount": 60000},
        {"name": "Bob", "amount": 60000},
    ]


@pytest.mark.asyncio
async def test_validate_cash_out_rejects_invalid_custom_split(db_session):
    """Validation should catch custom split totals that do not match line total."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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


@pytest.mark.asyncio
async def test_validate_cash_out_supports_line_item_discount_amount(db_session):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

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
        participant_names=["Alice", "Bob"],
        line_items=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 120000,
                "discount_amount": 20000,
                "participant_names": ["Alice", "Bob"],
            }
        ],
    )

    assert result["ok"] is True
    assert result["computed_total"] == 100000
    assert result["normalized_draft"]["total_amount"] == 100000
    assert result["normalized_draft"]["line_items"][0]["discount_amount"] == 20000
    assert result["normalized_draft"]["line_items"][0]["amount"] == 100000
    assert {s["name"]: s["amount"] for s in result["shares"]} == {
        "Alice": 50000,
        "Bob": 50000,
    }
    assert result["line_item_shares"][0]["shares"] == [
        {"name": "Alice", "amount": 50000},
        {"name": "Bob", "amount": 50000},
    ]


@pytest.mark.asyncio
async def test_validate_cash_out_returns_equal_shares_matching_create_expense(db_session):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Shares Preview", invite_code="SHARE1")
    db_session.add(tenant)
    await db_session.flush()
    db_session.add_all(
        [
            TenantMember(tenant_id=tenant.id, name=name, balance=0)
            for name in ("Alice", "Bob", "Cuong")
        ]
    )
    await db_session.flush()

    validated = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        title="Court",
        total_amount=100000,
        participant_names=["Alice", "Bob", "Cuong"],
    )

    expected = [
        {"name": "Alice", "amount": 33334},
        {"name": "Bob", "amount": 33333},
        {"name": "Cuong", "amount": 33333},
    ]
    assert validated["ok"] is True
    assert validated["shares"] == expected
    assert validated["line_item_shares"] == []
    assert sum(share["amount"] for share in validated["shares"]) == 100000

    created = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Court",
        "booking",
        100000,
        "equal",
        ["Alice", "Bob", "Cuong"],
    )
    assert created["success"] is True
    assert {s["name"]: s["amount"] for s in created["data"]["shares"]} == {
        share["name"]: share["amount"] for share in expected
    }


@pytest.mark.asyncio
async def test_validate_cash_out_multi_line_preview_matches_create_with_rounding(
    db_session,
):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Multi Preview", invite_code="SHARE2")
    db_session.add(tenant)
    await db_session.flush()
    db_session.add_all(
        [
            TenantMember(tenant_id=tenant.id, name=name, balance=0)
            for name in ("Alice", "Bob", "Cuong", "Dung")
        ]
    )
    await db_session.flush()

    participants = ["Alice", "Bob", "Cuong", "Dung"]
    line_items = [
        {
            "description": "cầu",
            "quantity": 1,
            "unit_price": 200000,
            "participant_names": ["Alice", "Bob", "Cuong", "Dung"],
        },
        {
            "description": "nước",
            "quantity": 1,
            "unit_price": 80000,
            "participant_names": ["Alice", "Bob", "Cuong", "Dung"],
        },
        {
            "description": "mặt sân",
            "quantity": 1,
            "unit_price": 100000,
            "participant_names": ["Alice", "Bob", "Cuong"],
        },
    ]

    validated = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        participant_names=participants,
        line_items=line_items,
    )

    assert validated["ok"] is True
    assert validated["computed_total"] == 380000
    shares = {s["name"]: s["amount"] for s in validated["shares"]}
    assert shares == {
        "Alice": 103334,
        "Bob": 103333,
        "Cuong": 103333,
        "Dung": 70000,
    }
    assert sum(shares.values()) == 380000

    line_shares = {
        line["description"]: {s["name"]: s["amount"] for s in line["shares"]}
        for line in validated["line_item_shares"]
    }
    assert line_shares["cầu"] == {
        "Alice": 50000,
        "Bob": 50000,
        "Cuong": 50000,
        "Dung": 50000,
    }
    assert line_shares["mặt sân"] == {
        "Alice": 33334,
        "Bob": 33333,
        "Cuong": 33333,
    }
    assert sum(line_shares["mặt sân"].values()) == 100000

    created = await create_multi_line_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        line_items,
        "equal",
        participants,
        category="booking",
    )
    assert created["success"] is True
    assert {s["name"]: s["amount"] for s in created["data"]["shares"]} == shares


@pytest.mark.asyncio
async def test_validate_cash_out_rejects_line_item_discount_above_subtotal(db_session):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(alice)
    await db_session.flush()

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        participant_names=["Alice"],
        line_items=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 50000,
                "discount_amount": 60000,
                "participant_names": ["Alice"],
            }
        ],
    )

    assert result["ok"] is False
    assert any("discount" in error.lower() for error in result["errors"])


@pytest.mark.asyncio
async def test_expense_security_and_rbac(db_session):
    """Test RBAC security enforcement across all expense-related tools."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST_SEC")
    db_session.add(tenant)
    await db_session.flush()

    # Alice is owner
    alice = TenantMember(tenant_id=tenant.id, name="Alice", role="owner", balance=0)
    # Bob is admin
    bob = TenantMember(tenant_id=tenant.id, name="Bob", role="admin", balance=0)
    # Charlie is a regular member
    charlie = TenantMember(
        tenant_id=tenant.id, name="Charlie", role="member", balance=0
    )
    # Dave is another regular member
    dave = TenantMember(tenant_id=tenant.id, name="Dave", role="member", balance=0)
    db_session.add_all([alice, bob, charlie, dave])
    await db_session.flush()
    tenant_id = tenant.id
    alice_id, bob_id = alice.id, bob.id
    charlie_id, dave_id = charlie.id, dave.id

    # 1. Test create_expense permission
    # Charlie tries to create an expense where created_by is Alice (unauthorized)
    with pytest.raises(ValueError, match="only the creator or admins/owners"):
        await create_expense(
            db_session,
            str(tenant_id),
            "Alice",
            "Alice",
            "Sân 1",
            "booking",
            100000,
            "equal",
            ["Alice", "Bob"],
            requester_member_id=str(charlie_id),
        )

    # Dave creates a valid open expense
    created = await create_expense(
        db_session,
        str(tenant_id),
        "Dave",
        "Charlie",  # Charlie paid
        "Court book",
        "booking",
        120000,
        "equal",
        ["Dave", "Charlie"],
        requester_member_id=str(dave_id),
    )
    cash_out_id = created["data"]["cash_out_id"]

    # 2. Test update_expense permission
    # Charlie tries to update Dave's expense (unauthorized)
    with pytest.raises(ValueError, match="only the creator or admins/owners"):
        await update_expense(
            db_session,
            str(tenant_id),
            cash_out_id,
            title="Hacked title",
            requester_member_id=str(charlie_id),
        )

    # 3. Test update_expense_payer permission
    # Dave (creator) can update payer
    await update_expense_payer(
        db_session,
        str(tenant_id),
        cash_out_id,
        "Dave",
        requester_member_id=str(dave_id),
    )

    # Charlie (non-creator member) cannot update payer
    with pytest.raises(ValueError, match="only the creator or admins/owners"):
        await update_expense_payer(
            db_session,
            str(tenant_id),
            cash_out_id,
            "Charlie",
            requester_member_id=str(charlie_id),
        )

    # 4. Test close_expense permission
    # Dave (creator, non-admin) cannot skip the participant majority.
    with pytest.raises(ValueError, match="requires 2 participant approval"):
        await close_expense(
            db_session, cash_out_id, str(tenant_id), requester_member_id=str(dave_id)
        )
    # Alice (owner) may override the threshold.
    await close_expense(
        db_session, cash_out_id, str(tenant_id), requester_member_id=str(alice_id)
    )

    # Dave creates another open expense to test deletion
    del_created = await create_expense(
        db_session,
        str(tenant_id),
        "Dave",
        "Dave",
        "Court book 2",
        "booking",
        100000,
        "equal",
        ["Dave", "Charlie"],
        requester_member_id=str(dave_id),
    )
    del_cash_out_id = del_created["data"]["cash_out_id"]

    # Charlie (unauthorized) cannot delete the open expense
    with pytest.raises(ValueError, match="only the creator or admins/owners"):
        await delete_expense(
            db_session,
            str(tenant_id),
            del_cash_out_id,
            requester_member_id=str(charlie_id),
        )

    # Dave (creator) can delete the open expense
    await delete_expense(
        db_session, str(tenant_id), del_cash_out_id, requester_member_id=str(dave_id)
    )

    # 5. Test cancel_expense permission
    # Dave (regular member creator) cannot cancel the CLOSED expense
    with pytest.raises(ValueError, match="only admins or owners"):
        await cancel_expense(
            db_session, str(tenant_id), cash_out_id, requester_member_id=str(dave_id)
        )

    # Bob (admin) can cancel the CLOSED expense
    await cancel_expense(
        db_session, str(tenant_id), cash_out_id, requester_member_id=str(bob_id)
    )


@pytest.mark.asyncio
async def test_reopen_expense_happy_path_and_rbac(db_session):
    """Test reopening closed/cancelled expenses back to open, including balance reversal and RBAC permissions."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.services.balance import recalculate
    from courtpay_mcp.tools.expense_tools import reopen_expense

    tenant = Tenant(name="Test Reopen Court", invite_code="REOPEN_TEST")
    db_session.add(tenant)
    await db_session.flush()

    # Alice is owner
    alice = TenantMember(tenant_id=tenant.id, name="Alice", role="owner", balance=0)
    # Dave is creator
    dave = TenantMember(tenant_id=tenant.id, name="Dave", role="member", balance=0)
    # Charlie is payer
    charlie = TenantMember(
        tenant_id=tenant.id, name="Charlie", role="member", balance=0
    )
    # Bob is another member
    bob = TenantMember(tenant_id=tenant.id, name="Bob", role="member", balance=0)
    db_session.add_all([alice, dave, charlie, bob])
    await db_session.flush()

    # Create and close an expense where:
    # Creator is Dave, Payer is Charlie, split is equal between Charlie and Bob (60000 VND total)
    created = await create_expense(
        db_session,
        str(tenant.id),
        "Dave",
        "Charlie",
        "Court Book 3",
        "booking",
        60000,
        "equal",
        ["Charlie", "Bob"],
        requester_member_id=str(dave.id),
    )
    cash_out_id = created["data"]["cash_out_id"]

    # Close the expense (Bob owes Charlie 30000 VND) with the owner override.
    await close_expense(
        db_session, cash_out_id, str(tenant.id), requester_member_id=str(alice.id)
    )

    # Dave (creator) wants to reopen it
    result = await reopen_expense(
        db_session, str(tenant.id), cash_out_id, requester_member_id=str(dave.id)
    )
    assert result["success"] is True
    assert result["data"]["status"] == "pending_approval"

    # Verify that the pending transfer from Bob to Charlie was cancelled
    stmt = select(Transfer).where(Transfer.cash_out_id == uuid.UUID(cash_out_id))
    transfers = list((await db_session.execute(stmt)).scalars().all())
    assert len(transfers) == 1
    assert transfers[0].status == "cancelled"

    # Verify balances were recalculated and restored back to normal
    await db_session.refresh(charlie)
    await db_session.refresh(bob)
    assert charlie.balance == 0
    assert bob.balance == 0

    # 2. Reopening a CANCELLED expense
    # Close it again with the owner override.
    await close_expense(
        db_session, cash_out_id, str(tenant.id), requester_member_id=str(alice.id)
    )
    # Cancel it
    await cancel_expense(
        db_session, str(tenant.id), cash_out_id, requester_member_id=str(alice.id)
    )
    # Payer (Charlie) reopens the CANCELLED expense
    result2 = await reopen_expense(
        db_session, str(tenant.id), cash_out_id, requester_member_id=str(charlie.id)
    )
    assert result2["success"] is True
    assert result2["data"]["status"] == "pending_approval"

    # 3. RBAC checks on reopen
    # Close it again with the owner override.
    await close_expense(
        db_session, cash_out_id, str(tenant.id), requester_member_id=str(alice.id)
    )
    # Bob is neither creator (Dave) nor payer (Charlie) nor admin/owner. Reopen should fail!
    with pytest.raises(ValueError, match="only the creator, payer, or admins/owners"):
        await reopen_expense(
            db_session, str(tenant.id), cash_out_id, requester_member_id=str(bob.id)
        )

    # 4. Cannot reopen already open expense
    # Reopen as owner first
    await reopen_expense(
        db_session, str(tenant.id), cash_out_id, requester_member_id=str(alice.id)
    )
    with pytest.raises(
        ValueError, match="Can only reopen closed or cancelled expenses"
    ):
        await reopen_expense(
            db_session, str(tenant.id), cash_out_id, requester_member_id=str(alice.id)
        )


# ---------------------------------------------------------------------------
# participant approval gate
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_approve_expense_majority_closes_and_settles(db_session):
    """Two participants: each approval is one vote; the second closes."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.tools._expense_vote import cast_expense_vote

    tenant = Tenant(name="Votes", invite_code="VOTE1")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    dave = TenantMember(tenant_id=tenant.id, name="Dave", balance=0)
    db_session.add_all([alice, bob, dave])
    await db_session.flush()
    tenant_id, alice_id, bob_id, dave_id = (
        tenant.id,
        alice.id,
        bob.id,
        dave.id,
    )

    created = await create_expense(
        db_session,
        str(tenant_id),
        "Alice",
        "Alice",
        "Court",
        "booking",
        100000,
        "equal",
        ["Alice", "Bob"],
    )
    cash_out_id = created["data"]["cash_out_id"]

    first = await cast_expense_vote(
        db_session, str(tenant_id), cash_out_id, str(alice_id), "approve"
    )
    assert first["data"]["status"] == "pending_approval"
    assert first["data"]["approvals_count"] == 1

    with pytest.raises(ValueError, match="only participants"):
        await cast_expense_vote(
            db_session, str(tenant_id), cash_out_id, str(dave_id), "approve"
        )

    second = await cast_expense_vote(
        db_session, str(tenant_id), cash_out_id, str(bob_id), "approve"
    )
    assert second["data"]["status"] == "closed"
    assert second["data"]["approvals_count"] == 2

    transfers = list(
        (
            await db_session.execute(
                select(Transfer).where(Transfer.cash_out_id == uuid.UUID(cash_out_id))
            )
        )
        .scalars()
        .all()
    )
    assert len(transfers) == 1
    assert transfers[0].from_member_id == bob_id
    assert transfers[0].to_member_id == alice_id


@pytest.mark.asyncio
async def test_reject_expense_majority_cancels(db_session):
    """Two rejections cancel the expense and create no transfers."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.tools._expense_vote import cast_expense_vote

    tenant = Tenant(name="Rejects", invite_code="VOTE2")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()
    tenant_id, alice_id, bob_id = tenant.id, alice.id, bob.id

    created = await create_expense(
        db_session,
        str(tenant_id),
        "Alice",
        "Alice",
        "Court",
        "booking",
        100000,
        "equal",
        ["Alice", "Bob"],
    )
    cash_out_id = created["data"]["cash_out_id"]

    await cast_expense_vote(
        db_session, str(tenant_id), cash_out_id, str(alice_id), "reject"
    )
    result = await cast_expense_vote(
        db_session, str(tenant_id), cash_out_id, str(bob_id), "reject"
    )
    assert result["data"]["status"] == "cancelled"

    transfers = list(
        (
            await db_session.execute(
                select(Transfer).where(Transfer.cash_out_id == uuid.UUID(cash_out_id))
            )
        )
        .scalars()
        .all()
    )
    assert transfers == []


@pytest.mark.asyncio
async def test_close_expense_gates_a_single_non_payer_voter(db_session):
    """One participant who is not the payer must still approve (required == 1)."""
    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
    from courtpay_mcp.tools._expense_vote import cast_expense_vote

    tenant = Tenant(name="One Voter", invite_code="ONEVOTER")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()
    tenant_id, alice_id, bob_id = tenant.id, alice.id, bob.id

    # Alice paid but has no share; Bob is the only voter.
    cash_out = await CashOutRepo(db_session).create_with_line_items(
        tenant_id=tenant_id,
        created_by=alice_id,
        paid_by=alice_id,
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 90000,
                "participant_shares": {bob_id: 90000},
            }
        ],
    )
    await db_session.commit()
    cash_out_id = cash_out.id

    with pytest.raises(ValueError, match="requires 1 participant approval"):
        await close_expense(
            db_session,
            str(cash_out_id),
            str(tenant_id),
            requester_member_id=str(alice_id),
        )

    # No debt was created by the rejected close.
    transfers = list(
        (
            await db_session.execute(
                select(Transfer).where(Transfer.cash_out_id == cash_out_id)
            )
        )
        .scalars()
        .all()
    )
    assert transfers == []
    status = (
        await db_session.execute(
            select(CashOut.status).where(CashOut.id == cash_out_id)
        )
    ).scalar_one()
    assert status == "pending_approval"

    # The sole voter's approval is the consent the gate waits for.
    result = await cast_expense_vote(
        db_session, str(tenant_id), str(cash_out_id), str(bob_id), "approve"
    )
    assert result["data"]["status"] == "closed"


@pytest.mark.asyncio
async def test_close_expense_allows_sole_payer_without_approval(db_session):
    """When the payer is the only participant, no consent is required."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.repositories.cash_out_repo import CashOutRepo

    tenant = Tenant(name="Sole Payer", invite_code="SOLEPAY")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    db_session.add(alice)
    await db_session.flush()

    cash_out = await CashOutRepo(db_session).create_with_line_items(
        tenant_id=tenant.id,
        created_by=alice.id,
        paid_by=alice.id,
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 90000,
                "participant_shares": {alice.id: 90000},
            }
        ],
    )
    await db_session.commit()

    result = await close_expense(
        db_session,
        str(cash_out.id),
        str(tenant.id),
        requester_member_id=str(alice.id),
    )
    assert result["data"]["status"] == "closed"


@pytest.mark.asyncio
async def test_create_multi_line_expense_accepts_fractional_quantity(db_session):
    """MCP keeps the decimal contract: 1.5 × 10,000 is 15,000, not 10,000."""
    from decimal import Decimal as _Decimal

    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Fractional MCP", invite_code="FRAC123")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    result = await create_multi_line_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        [
            {
                "description": "Shuttles",
                "quantity": 1.5,
                "unit_price": 10_000,
                "participant_names": ["Alice", "Bob"],
            }
        ],
        "equal",
        ["Alice", "Bob"],
        category="equipment",
    )
    assert result["success"] is True
    assert result["data"]["total_amount"] == 15_000

    cash_out = (
        await db_session.execute(select(CashOut).where(CashOut.tenant_id == tenant.id))
    ).scalar_one()
    line = (
        await db_session.execute(
            select(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out.id)
        )
    ).scalar_one()
    assert line.quantity == _Decimal("1.5")
    assert line.amount == 15_000

    detail = await get_expense_detail(db_session, str(tenant.id), str(cash_out.id))
    assert detail["data"]["line_items"][0]["quantity"] == 1.5


def test_mcp_line_subtotal_uses_half_up():
    from decimal import Decimal

    from courtpay_mcp.money import line_subtotal

    assert line_subtotal(Decimal("1.005"), 100) == 101
    assert line_subtotal(Decimal("1.5"), 10_000) == 15_000


def test_recurring_item_amounts_uses_decimal_half_up():
    from decimal import Decimal as _Decimal
    from types import SimpleNamespace

    from courtpay_mcp.tools.recurring_tools import _recurring_item_amounts

    recurring = SimpleNamespace(total_amount=0)
    qty, _price, _discount, subtotal, amount = _recurring_item_amounts(
        {"quantity": 1.005, "unit_price": 100}, recurring
    )
    assert qty == _Decimal("1.005")
    assert subtotal == amount == 101

    repo = __import__(
        "courtpay_mcp.repositories.cash_out_repo", fromlist=["CashOutRepo"]
    ).CashOutRepo.__new__(
        __import__(
            "courtpay_mcp.repositories.cash_out_repo", fromlist=["CashOutRepo"]
        ).CashOutRepo
    )
    items, total = repo._process_line_items(
        [
            {
                "description": "Shuttles",
                "quantity": 1.005,
                "unit_price": 100,
                "amount": 100.49999999999999,
                "participant_shares": {},
            }
        ]
    )
    assert total == items[0]["amount"] == 101


# ---------------------------------------------------------------------------
# participant_slots
# ---------------------------------------------------------------------------


def _ten_member_slots():
    """Ten participants where the first takes two slots (eleven in total)."""
    participant_ids = [f"member-{i}" for i in range(10)]
    slots = {pid: 1 for pid in participant_ids}
    slots[participant_ids[0]] = 2
    return participant_ids, slots


def test_equal_split_with_slots_weights_the_extra_slot():
    """Eleven slots over ten members: the two-slot member pays two shares."""
    from courtpay_mcp.tools._expense_shares import calculate_shares

    participant_ids, slots = _ten_member_slots()

    shares = calculate_shares(1_000_000, participant_ids, "equal", slots=slots)

    assert sum(shares.values()) == 1_000_000
    assert shares[participant_ids[0]] == 181_819
    assert {shares[pid] for pid in participant_ids[1:]} == {90_909}


@pytest.mark.parametrize("total_amount", [0, 1, 7, 100, 150_000, 999_999])
@pytest.mark.parametrize("count", [1, 2, 3, 7])
def test_all_single_slots_match_the_plain_equal_split(total_amount, count):
    """One slot each must reproduce the old equal split exactly."""
    from courtpay_mcp.tools._expense_shares import _equal_shares, calculate_shares

    participant_ids = [f"member-{i}" for i in range(count)]
    slots = {pid: 1 for pid in participant_ids}

    assert calculate_shares(
        total_amount, participant_ids, "equal", slots=slots
    ) == _equal_shares(total_amount, participant_ids)
    assert calculate_shares(total_amount, participant_ids, "equal") == _equal_shares(
        total_amount, participant_ids
    )


def test_calculate_shares_rejects_invalid_slots():
    from courtpay_mcp.tools._expense_shares import calculate_shares

    participant_ids = ["alice", "bob"]

    with pytest.raises(ValueError, match="non-participant"):
        calculate_shares(100, participant_ids, "equal", slots={"carol": 1})
    with pytest.raises(ValueError, match="integer >= 1"):
        calculate_shares(100, participant_ids, "equal", slots={"alice": 0})
    with pytest.raises(ValueError, match="integer >= 1"):
        calculate_shares(100, participant_ids, "equal", slots={"alice": True})
    with pytest.raises(ValueError, match="Total slots cannot exceed 1000"):
        calculate_shares(100, participant_ids, "equal", slots={"alice": 1000, "bob": 1})
    with pytest.raises(ValueError, match="only supported for equal splits"):
        calculate_shares(
            100,
            participant_ids,
            "custom",
            {"alice": 100, "bob": 0},
            slots={"alice": 1},
        )


@pytest.mark.asyncio
async def test_validate_cash_out_reports_invalid_participant_slots(db_session):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Slots Validate", invite_code="SLOTV1")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    def line_with_slots(slots):
        return [
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 100_000,
                "participant_names": ["Alice", "Bob"],
                "participant_slots": slots,
            }
        ]

    zero_slot = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        participant_names=["Alice", "Bob"],
        line_items=line_with_slots({"Alice": 0}),
    )
    assert zero_slot["ok"] is False
    assert any("integer >= 1" in error for error in zero_slot["errors"])

    stranger_slot = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        participant_names=["Alice", "Bob"],
        line_items=line_with_slots({"Carol": 1}),
    )
    assert stranger_slot["ok"] is False
    assert any("non-participant: Carol" in error for error in stranger_slot["errors"])
    assert stranger_slot["missing_members"] == ["Carol"]


@pytest.mark.asyncio
async def test_validate_cash_out_accepts_valid_participant_slots(db_session):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Slots Valid", invite_code="SLOTV2")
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
        participant_names=["Alice", "Bob"],
        line_items=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 300_000,
                "participant_names": ["Alice", "Bob"],
                "participant_slots": {"Alice": 2, "Bob": 1},
            }
        ],
    )

    assert result["ok"] is True
    assert result["errors"] == []
    assert result["normalized_draft"]["line_items"][0]["participant_slots"] == {
        "Alice": 2,
        "Bob": 1,
    }


@pytest.mark.asyncio
async def test_create_multi_line_expense_persists_slot_count(db_session):
    """A two-slot member pays two shares and the split row keeps the count."""
    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Slots Persist", invite_code="SLOTP1")
    db_session.add(tenant)
    await db_session.flush()

    members = [
        TenantMember(tenant_id=tenant.id, name=f"Member {i}", balance=0)
        for i in range(10)
    ]
    db_session.add_all(members)
    await db_session.flush()

    participant_names = [member.name for member in members]
    slots = {name: 1 for name in participant_names}
    slots[participant_names[0]] = 2

    result = await create_multi_line_expense(
        db_session,
        str(tenant.id),
        "Member 0",
        "Member 0",
        [
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 1_000_000,
                "participant_names": participant_names,
                "participant_slots": slots,
            }
        ],
        "equal",
        participant_names,
        category="booking",
    )

    assert result["success"] is True
    shares_by_name = {s["name"]: s["amount"] for s in result["data"]["shares"]}
    assert shares_by_name[participant_names[0]] == 181_819
    assert sum(shares_by_name.values()) == 1_000_000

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
                select(CashOutLineSplit).where(
                    CashOutLineSplit.cash_out_line_item_id == line_item.id
                )
            )
        ).scalars()
    )

    slot_counts = {split.member_id: split.slot_count for split in splits}
    share_amounts = {split.member_id: split.share_amount for split in splits}

    assert slot_counts[members[0].id] == 2
    assert all(slot_counts[member.id] == 1 for member in members[1:])
    assert share_amounts[members[0].id] == 181_819
    assert sum(share_amounts.values()) == 1_000_000


@pytest.mark.asyncio
async def test_create_multi_line_expense_rejects_slots_on_custom_split(db_session):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Slots Custom", invite_code="SLOTC1")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    with pytest.raises(ValueError, match="only supported for equal splits"):
        await create_multi_line_expense(
            db_session,
            str(tenant.id),
            "Alice",
            "Alice",
            [
                {
                    "description": "Snacks",
                    "quantity": 1,
                    "unit_price": 60_000,
                    "participant_names": ["Alice", "Bob"],
                    "split_type": "custom",
                    "custom_splits": {"Alice": 40_000, "Bob": 20_000},
                    "participant_slots": {"Alice": 2},
                }
            ],
            "equal",
            ["Alice", "Bob"],
            category="ministop",
        )


@pytest.mark.asyncio
async def test_execute_recurring_applies_participant_slots(db_session):
    """A template's slot map survives storage and weights the generated splits."""
    import json

    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
    from courtpay_mcp.models.recurring_cash_out import RecurringCashOut
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.tools.recurring_tools import execute_recurring

    tenant = Tenant(name="Slots Recurring", invite_code="SLOTR1")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    charlie = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([alice, bob, charlie])
    await db_session.flush()

    recurring = RecurringCashOut(
        tenant_id=tenant.id,
        created_by=alice.id,
        paid_by=alice.id,
        title="Weekly court",
        category="booking",
        total_amount=1_000_000,
        discount_amount=0,
        line_items=json.dumps(
            [
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 1_000_000,
                    "split_type": "equal",
                    "participant_names": ["Alice", "Bob", "Charlie"],
                    "participant_slots": {"Alice": 2, "Bob": 1, "Charlie": 1},
                }
            ]
        ),
        cron_pattern="weekly:mon",
        is_active=True,
    )
    db_session.add(recurring)
    await db_session.flush()

    result = await execute_recurring(db_session, str(tenant.id), str(recurring.id))

    assert result["success"] is True
    assert result["data"]["total_amount"] == 1_000_000

    cash_out = (
        await db_session.execute(
            select(CashOut).where(
                CashOut.id == uuid.UUID(result["data"]["cash_out_id"])
            )
        )
    ).scalar_one()
    line_item = (
        await db_session.execute(
            select(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out.id)
        )
    ).scalar_one()
    splits = list(
        (
            await db_session.execute(
                select(CashOutLineSplit).where(
                    CashOutLineSplit.cash_out_line_item_id == line_item.id
                )
            )
        ).scalars()
    )

    slot_counts = {split.member_id: split.slot_count for split in splits}
    share_amounts = {split.member_id: split.share_amount for split in splits}

    assert slot_counts == {alice.id: 2, bob.id: 1, charlie.id: 1}
    assert share_amounts == {alice.id: 500_000, bob.id: 250_000, charlie.id: 250_000}


@pytest.mark.asyncio
async def test_create_recurring_rejects_invalid_participant_slots(db_session):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.tools.recurring_tools import create_recurring

    tenant = Tenant(name="Slots Recurring Bad", invite_code="SLOTR2")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    with pytest.raises(ValueError, match="non-participant: Carol"):
        await create_recurring(
            db_session,
            str(tenant.id),
            "Alice",
            "Alice",
            "Weekly court",
            "booking",
            100_000,
            "weekly:mon",
            line_items=[
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 100_000,
                    "split_type": "equal",
                    "participant_names": ["Alice", "Bob"],
                    "participant_slots": {"Carol": 1},
                }
            ],
        )


@pytest.mark.asyncio
async def test_create_recurring_stores_participant_slots(db_session):
    """The template keeps the slot map for every future execution."""
    import json

    from courtpay_mcp.models.recurring_cash_out import RecurringCashOut
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.tools.recurring_tools import create_recurring

    tenant = Tenant(name="Slots Recurring Store", invite_code="SLOTR3")
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    result = await create_recurring(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Weekly court",
        "booking",
        300_000,
        "weekly:mon",
        line_items=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 300_000,
                "split_type": "equal",
                "participant_names": ["Alice", "Bob"],
                "participant_slots": {"Alice": 2, "Bob": 1},
            }
        ],
    )
    assert result["success"] is True

    recurring = (
        await db_session.execute(
            select(RecurringCashOut).where(
                RecurringCashOut.id == uuid.UUID(result["data"]["id"])
            )
        )
    ).scalar_one()
    stored_items = json.loads(recurring.line_items)
    assert stored_items[0]["participant_slots"] == {"Alice": 2, "Bob": 1}


def test_slot_validation_rejects_non_mapping():
    import pytest as _pytest

    from courtpay_mcp.tools._expense_shares import _validate_participant_slots

    with _pytest.raises(ValueError, match="participant_slots"):
        _validate_participant_slots(["Alice"], ["Alice"], "equal")  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_validate_cash_out_warns_when_the_given_total_differs_from_line_items(
    db_session,
):
    """A stated total that is not the number written must be reported.

    The receipt may carry VAT or a discount the line items do not, so the
    line-item total wins - but silently replacing what the user said hides
    a mismatch (500.000đ qouted, 480.000đ recorded) behind ok=true.
    """
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="PROBE1")
    db_session.add(tenant)
    await db_session.flush()
    db_session.add_all(
        [
            TenantMember(tenant_id=tenant.id, name="Alice", balance=0),
            TenantMember(tenant_id=tenant.id, name="Bob", balance=0),
        ]
    )
    await db_session.flush()

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        participant_names=["Alice", "Bob"],
        title="San cau long",
        total_amount=500000,
        line_items=[
            {"description": "San", "quantity": 1, "unit_price": 280000},
            {"description": "Nuoc", "quantity": 1, "unit_price": 200000},
        ],
    )

    assert result["computed_total"] == 480000
    assert any("480,000" in warning and "500,000" in warning for warning in result["warnings"])


@pytest.mark.asyncio
async def test_validate_cash_out_matches_final_payable_marker_without_diacritics(
    db_session,
):
    """Receipt notes written unaccented keep the stated total.

    "phai tra 500k" is the same row as "phải trả 500k"; matching the accented
    spelling only threw the stated total away for unaccented notes.
    """
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="PROBE2")
    db_session.add(tenant)
    await db_session.flush()
    db_session.add_all(
        [
            TenantMember(tenant_id=tenant.id, name="Alice", balance=0),
            TenantMember(tenant_id=tenant.id, name="Bob", balance=0),
        ]
    )
    await db_session.flush()

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        participant_names=["Alice", "Bob"],
        title="San cau long",
        total_amount=500000,
        line_items=[{"description": "San", "quantity": 1, "unit_price": 480000}],
        notes="Tam tinh 480k, VAT 20k, phai tra 500k",
    )

    assert result["computed_total"] == 500000
    assert result["normalized_draft"]["total_amount"] == 500000
    assert result["warnings"]


@pytest.mark.asyncio
async def test_validate_cash_out_does_not_warn_when_the_total_matches(db_session):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="PROBE3")
    db_session.add(tenant)
    await db_session.flush()
    db_session.add_all(
        [
            TenantMember(tenant_id=tenant.id, name="Alice", balance=0),
            TenantMember(tenant_id=tenant.id, name="Bob", balance=0),
        ]
    )
    await db_session.flush()

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        participant_names=["Alice", "Bob"],
        title="San cau long",
        total_amount=480000,
        line_items=[{"description": "San", "quantity": 1, "unit_price": 480000}],
    )

    assert result["computed_total"] == 480000
    assert result["warnings"] == []


async def _seed_two_members(db_session, invite_code: str):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code=invite_code)
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()
    return tenant, alice, bob


@pytest.mark.asyncio
async def test_create_expense_refuses_a_draft_validation_rejects(db_session):
    """The write path runs validate_cash_out itself, before touching the table.

    A model that goes straight to create_expense must not be able to record a
    0đ expense, which validate_cash_out rejects.
    """
    from sqlalchemy import func, select

    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.tools._expense_create import create_expense

    tenant, alice, bob = await _seed_two_members(db_session, "GATE01")

    with pytest.raises(ValueError, match="positive total_amount"):
        await create_expense(
            db_session,
            str(tenant.id),
            str(alice.id),
            str(alice.id),
            "Zero",
            "booking",
            0,
            "equal",
            [str(alice.id), str(bob.id)],
            requester_member_id=str(alice.id),
        )

    count = await db_session.execute(select(func.count()).select_from(CashOut))
    assert count.scalar_one() == 0


@pytest.mark.asyncio
async def test_create_expense_refuses_a_blank_title(db_session):
    from sqlalchemy import func, select

    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.tools._expense_create import create_expense

    tenant, alice, bob = await _seed_two_members(db_session, "GATE02")

    with pytest.raises(ValueError, match="requires a title"):
        await create_expense(
            db_session,
            str(tenant.id),
            str(alice.id),
            str(alice.id),
            "",
            "booking",
            100000,
            "equal",
            [str(alice.id), str(bob.id)],
            requester_member_id=str(alice.id),
        )

    count = await db_session.execute(select(func.count()).select_from(CashOut))
    assert count.scalar_one() == 0


@pytest.mark.asyncio
async def test_create_multi_line_expense_refuses_what_validation_rejects(db_session):
    from sqlalchemy import func, select

    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.tools._expense_create import create_multi_line_expense

    tenant, alice, bob = await _seed_two_members(db_session, "GATE03")

    with pytest.raises(ValueError, match="positive unit_price"):
        await create_multi_line_expense(
            db_session,
            str(tenant.id),
            str(alice.id),
            str(alice.id),
            [{"description": "San", "quantity": 1, "unit_price": 0}],
            "equal",
            [str(alice.id), str(bob.id)],
            "booking",
            requester_member_id=str(alice.id),
        )

    count = await db_session.execute(select(func.count()).select_from(CashOut))
    assert count.scalar_one() == 0


@pytest.mark.asyncio
async def test_create_expense_writes_the_supplied_line_items(db_session):
    """A receipt read from a photo is stored with its own rows, not one blob.

    The single-line tool used to write qty 1 x total, so the item cost and the
    VAT row the receipt shows were lost and could never be checked.
    """
    from sqlalchemy import select, update

    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
    from courtpay_mcp.tools._register_expense import create_expense

    tenant, alice, bob = await _seed_two_members(db_session, "PHOTO1")

    tenant_token = tenant_id_var.set(str(tenant.id))
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_expense(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="San cau long 25/11",
                category="booking",
                total_amount=480000,
                split_type="equal",
                participant_names=["Alice", "Bob"],
                line_items=[
                    {"description": "San", "quantity": 1, "unit_price": 280000},
                    {"description": "Nuoc", "quantity": 1, "unit_price": 200000},
                ],
            )
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    assert result["success"] is True
    assert result["data"]["total_amount"] == 480000

    cash_out = await db_session.get(CashOut, uuid.UUID(result["data"]["cash_out_id"]))
    lines = (
        await db_session.execute(
            select(CashOutLineItem)
            .where(CashOutLineItem.cash_out_id == cash_out.id)
            .order_by(CashOutLineItem.sort_order)
        )
    ).scalars().all()
    assert [(line.description, line.amount) for line in lines] == [
        ("San", 280000),
        ("Nuoc", 200000),
    ]
    assert sum(line.amount for line in lines) == cash_out.total_amount


@pytest.mark.asyncio
async def test_create_expense_records_the_paid_total_with_the_bill_discount(db_session):
    """Paid total + discount are stored; VAT is not a row anywhere."""
    from sqlalchemy import select, update

    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
    from courtpay_mcp.tools._register_expense import create_expense

    tenant, alice, _bob = await _seed_two_members(db_session, "PHOTO2")

    tenant_token = tenant_id_var.set(str(tenant.id))
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_expense(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="Hoa don sieu thi",
                category="ministop",
                total_amount=480000,
                split_type="equal",
                participant_names=["Alice", "Bob"],
                line_items=[
                    {"description": "Gao", "quantity": 1, "unit_price": 300000},
                    {"description": "Sua", "quantity": 2, "unit_price": 100000},
                ],
                discount_amount=20000,
            )
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    assert result["success"] is True
    assert result["data"]["total_amount"] == 480000

    cash_out = await db_session.get(CashOut, uuid.UUID(result["data"]["cash_out_id"]))
    assert cash_out.total_amount == 480000

    lines = (
        await db_session.execute(
            select(CashOutLineItem)
            .where(CashOutLineItem.cash_out_id == cash_out.id)
            .order_by(CashOutLineItem.sort_order)
        )
    ).scalars().all()
    assert [line.discount_amount for line in lines] == [12000, 8000]
    assert sum(line.amount for line in lines) == 480000

    splits = (
        await db_session.execute(select(CashOutLineSplit))
    ).scalars().all()
    assert sum(split.share_amount for split in splits) == 480000


@pytest.mark.asyncio
async def test_create_expense_keeps_paid_total_and_discount_without_line_items(db_session):
    """Summary receipt: parent total = paid, parent discount = printed, no rows."""
    from sqlalchemy import select, update

    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
    from courtpay_mcp.tools._register_expense import create_expense

    tenant, alice, _bob = await _seed_two_members(db_session, "SUMMARY")

    tenant_token = tenant_id_var.set(str(tenant.id))
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_expense(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="Hoa don sieu thi 25/11",
                category="ministop",
                total_amount=480000,
                split_type="equal",
                participant_names=["Alice", "Bob"],
                discount_amount=20000,
            )
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    assert result["success"] is True
    assert result["data"]["total_amount"] == 480000
    assert result["data"]["discount_amount"] == 20000
    assert sum(share["amount"] for share in result["data"]["shares"]) == 480000

    cash_out = await db_session.get(CashOut, uuid.UUID(result["data"]["cash_out_id"]))
    assert cash_out.total_amount == 480000
    assert cash_out.discount_amount == 20000

    lines = (
        await db_session.execute(
            select(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out.id)
        )
    ).scalars().all()
    assert len(lines) == 1
    assert lines[0].amount == 500000  # pre-discount; the CashOut carries the 20.000
    assert lines[0].discount_amount == 0

    splits = (
        await db_session.execute(
            select(CashOutLineSplit).where(
                CashOutLineSplit.cash_out_line_item_id == lines[0].id
            )
        )
    ).scalars().all()
    assert sum(split.share_amount for split in splits) == 480000


@pytest.mark.asyncio
async def test_create_expense_allows_a_discount_larger_than_the_paid_total(db_session):
    """A 60% sale: 100.000 gross, 60.000 off, 40.000 paid."""
    from sqlalchemy import select, update

    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
    from courtpay_mcp.tools._register_expense import create_expense

    tenant, alice, _bob = await _seed_two_members(db_session, "SALE60")

    tenant_token = tenant_id_var.set(str(tenant.id))
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_expense(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="Sale 60% sieu thi",
                category="ministop",
                total_amount=40000,
                split_type="equal",
                participant_names=["Alice", "Bob"],
                discount_amount=60000,
            )
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    assert result["success"] is True
    assert result["data"]["total_amount"] == 40000
    assert result["data"]["discount_amount"] == 60000
    assert sum(share["amount"] for share in result["data"]["shares"]) == 40000

    cash_out = await db_session.get(CashOut, uuid.UUID(result["data"]["cash_out_id"]))
    assert (cash_out.total_amount, cash_out.discount_amount) == (40000, 60000)

    lines = (
        await db_session.execute(
            select(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out.id)
        )
    ).scalars().all()
    assert [line.amount for line in lines] == [100000]

    splits = (
        await db_session.execute(
            select(CashOutLineSplit).where(
                CashOutLineSplit.cash_out_line_item_id == lines[0].id
            )
        )
    ).scalars().all()
    assert sum(split.share_amount for split in splits) == 40000


@pytest.mark.asyncio
async def test_create_expense_refuses_a_tax_row(db_session):
    """VAT is never itemised; the printed total already contains it."""
    from sqlalchemy import func, select

    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
    from courtpay_mcp.tools._register_expense import create_expense

    tenant, alice, _bob = await _seed_two_members(db_session, "PHOTO3")

    tenant_token = tenant_id_var.set(str(tenant.id))
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_expense(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="Hoa don sieu thi",
                category="ministop",
                total_amount=550000,
                split_type="equal",
                participant_names=["Alice", "Bob"],
                line_items=[
                    {"description": "Gao", "quantity": 1, "unit_price": 500000},
                    {"description": "VAT 10%", "quantity": 1, "unit_price": 50000},
                ],
            )
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    assert result["success"] is False
    assert "Do not record VAT" in result["message"]
    count = await db_session.execute(select(func.count()).select_from(CashOut))
    assert count.scalar_one() == 0


@pytest.mark.asyncio
async def test_create_expense_refuses_rows_that_do_not_reach_the_paid_total(db_session):
    from sqlalchemy import func, select

    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
    from courtpay_mcp.tools._register_expense import create_expense

    tenant, alice, _bob = await _seed_two_members(db_session, "PHOTO4")

    tenant_token = tenant_id_var.set(str(tenant.id))
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_expense(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="Hoa don sieu thi",
                category="ministop",
                total_amount=400000,
                split_type="equal",
                participant_names=["Alice", "Bob"],
                line_items=[{"description": "Gao", "quantity": 1, "unit_price": 500000}],
            )
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    assert result["success"] is False
    assert "ask the user which amount is right" in result["message"]
    count = await db_session.execute(select(func.count()).select_from(CashOut))
    assert count.scalar_one() == 0


@pytest.mark.asyncio
async def test_list_expenses_breaks_created_at_ties_by_id(db_session):
    """Two rows written in the same transaction share a timestamp.

    Without an id tie-break "newest first" is whatever the database feels
    like, so the eval oracle and the tool can disagree about which expense
    is the latest.
    """
    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Tie Court", invite_code="TIE123")
    db_session.add(tenant)
    await db_session.flush()
    db_session.add(TenantMember(tenant_id=tenant.id, name="Alice", balance=0))
    await db_session.flush()

    for title in ("First", "Second"):
        await create_expense(
            db_session,
            str(tenant.id),
            "Alice",
            "Alice",
            title,
            "other",
            10000,
            "equal",
            ["Alice"],
        )

    await db_session.execute(
        update(CashOut)
        .where(CashOut.tenant_id == tenant.id)
        .values(created_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
    )
    await db_session.flush()

    result = await list_expenses(db_session, str(tenant.id))
    ids = [row["id"] for row in result["data"]["expenses"]]

    assert ids == sorted(ids, reverse=True)
