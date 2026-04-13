"""RED tests for reporting service.

These tests should FAIL initially because the implementation doesn't exist yet.
After implementation, they should all pass.
"""

import uuid
from datetime import datetime, date

import pytest

from app.services.reporting.service import ReportingService
from app.schemas.report import (
    ReportSummary,
    CategorySummary,
    DebtEntry,
    MonthlyBreakdown,
)


@pytest.mark.asyncio
@pytest.mark.integration
async def test_summary_totals_by_category(db_session):
    """Test summary report aggregates totals by category."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    # Create test data
    from app.models.tenant_member import TenantMember
    from app.models.payment import Payment
    from app.models.cash_out import CashOut, CashOutParticipant

    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="Test User",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)

    # Add payments
    payment1 = Payment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=member_id,
        amount=500_000,
        source="cash",
        status="verified",
    )
    payment2 = Payment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=member_id,
        amount=300_000,
        source="sepay",
        status="verified",
    )
    db_session.add_all([payment1, payment2])

    # Add cash outs with different categories
    cash_out1 = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=member_id,
        paid_by=member_id,
        title="Court Booking",
        category="booking",
        total_amount=300_000,
        split_type="equal",
        status="closed",
    )
    db_session.add(cash_out1)

    cop1 = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out1.id,
        member_id=member_id,
        share_amount=100_000,
    )
    db_session.add(cop1)

    cash_out2 = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=member_id,
        paid_by=member_id,
        title="Ministop",
        category="ministop",
        total_amount=150_000,
        split_type="equal",
        status="closed",
    )
    db_session.add(cash_out2)

    cop2 = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out2.id,
        member_id=member_id,
        share_amount=150_000,
    )
    db_session.add(cop2)

    await db_session.commit()

    # Test the service
    service = ReportingService(db_session)
    summary = await service.summary(tenant_id)

    assert summary.total_payments == 800_000
    assert summary.total_cash_outs == 450_000
    assert summary.total_transfers == 0

    # Check category breakdown
    categories = {cat.category: cat for cat in summary.by_category}
    assert categories["booking"].total_amount == 300_000
    assert categories["booking"].count == 1
    assert categories["ministop"].total_amount == 150_000
    assert categories["ministop"].count == 1


@pytest.mark.asyncio
@pytest.mark.integration
async def test_monthly_breakdown(db_session):
    """Test monthly report groups transactions by month."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    # Create test data with different dates
    from app.models.tenant_member import TenantMember
    from app.models.payment import Payment

    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="Test User",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)

    # Add payment in January
    payment1 = Payment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=member_id,
        amount=500_000,
        source="cash",
        status="verified",
        created_at=datetime(2026, 1, 15, 10, 0, 0),
    )
    # Add payment in February
    payment2 = Payment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=member_id,
        amount=300_000,
        source="sepay",
        status="verified",
        created_at=datetime(2026, 2, 15, 10, 0, 0),
    )
    db_session.add_all([payment1, payment2])
    await db_session.commit()

    # Test the service
    service = ReportingService(db_session)
    monthly = await service.monthly_breakdown(tenant_id)

    assert len(monthly) == 2
    assert monthly[0].month == date(2026, 1, 1)
    assert monthly[0].total_payments == 500_000
    assert monthly[1].month == date(2026, 2, 1)
    assert monthly[1].total_payments == 300_000


@pytest.mark.asyncio
@pytest.mark.integration
async def test_debt_report(db_session):
    """Test debt report shows who owes whom with simplification."""
    tenant_id = uuid.uuid4()

    # Create members with different balances
    from app.models.tenant_member import TenantMember

    member_a = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Alice",
        balance=-50_000,  # owes money
        joined_at=datetime.now(),
    )
    member_b = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Bob",
        balance=30_000,  # owed money
        joined_at=datetime.now(),
    )
    member_c = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Charlie",
        balance=20_000,  # owed money
        joined_at=datetime.now(),
    )
    db_session.add_all([member_a, member_b, member_c])
    await db_session.commit()

    # Test the service
    service = ReportingService(db_session)
    debts = await service.debts(tenant_id)

    # Alice owes 50k total, split between Bob and Charlie
    assert len(debts) >= 1

    # Verify all debt entries have valid data
    for debt in debts:
        assert debt.from_member_id is not None
        assert debt.to_member_id is not None
        assert debt.amount > 0
        assert debt.from_name != ""
        assert debt.to_name != ""


@pytest.mark.asyncio
@pytest.mark.integration
async def test_export_csv(db_session):
    """Test CSV export generates valid CSV data."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    # Create test data
    from app.models.tenant_member import TenantMember
    from app.models.payment import Payment

    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="Test User",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)

    payment = Payment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=member_id,
        amount=500_000,
        source="cash",
        status="verified",
    )
    db_session.add(payment)
    await db_session.commit()

    # Test the service
    from app.services.reporting.export import export_to_csv
    csv_data = await export_to_csv(db_session, tenant_id)

    # Verify CSV format
    assert isinstance(csv_data, str)
    assert len(csv_data) > 0
    assert "member" in csv_data.lower() or "payment" in csv_data.lower()


@pytest.mark.asyncio
@pytest.mark.integration
async def test_summary_no_data(db_session):
    """Test summary returns zeros when no data exists."""
    tenant_id = uuid.uuid4()

    service = ReportingService(db_session)
    summary = await service.summary(tenant_id)

    assert summary.total_payments == 0
    assert summary.total_cash_outs == 0
    assert summary.total_transfers == 0
    assert len(summary.by_category) == 0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_debts_all_zero_balances(db_session):
    """Test debt report returns empty when all balances are zero."""
    tenant_id = uuid.uuid4()

    from app.models.tenant_member import TenantMember

    member1 = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="User1",
        balance=0,
        joined_at=datetime.now(),
    )
    member2 = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="User2",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([member1, member2])
    await db_session.commit()

    service = ReportingService(db_session)
    debts = await service.debts(tenant_id)

    assert len(debts) == 0
