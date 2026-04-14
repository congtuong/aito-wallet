"""TDD tests for report tools.

These tests are written FIRST (TDD RED phase) to define the expected behavior.
"""
import uuid
import pytest
from datetime import datetime, timezone
from app.tools.report_tools import get_summary, get_debts, get_monthly_report


@pytest.mark.asyncio
async def test_get_summary_totals(db_session):
    """Test that get_summary returns correct totals."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.models.payment import Payment
    from app.models.cash_out import CashOut, CashOutParticipant

    # Create tenant and member
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(member)
    await db_session.flush()

    # Add verified payment
    payment = Payment(
        tenant_id=tenant.id,
        member_id=member.id,
        amount=100000,
        source="cash",
        status="verified",
    )
    db_session.add(payment)

    # Add closed cash out
    cash_out = CashOut(
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Booking",
        category="booking",
        total_amount=60000,
        split_type="equal",
        status="closed",
    )
    db_session.add(cash_out)
    await db_session.flush()

    participant = CashOutParticipant(
        cash_out_id=cash_out.id,
        member_id=member.id,
        share_amount=60000,
    )
    db_session.add(participant)
    await db_session.flush()

    # Get summary
    result = await get_summary(db_session, str(tenant.id))

    assert "100,000" in result  # Total payments
    assert "60,000" in result  # Total cash outs


@pytest.mark.asyncio
async def test_get_debts_simplification(db_session):
    """Test that get_debts simplifies debt relationships."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    # Create tenant and members with debts
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    # Alice: +100k (is owed), Bob: -50k (owes), Charlie: -50k (owes)
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=-50000)
    charlie = TenantMember(tenant_id=tenant.id, name="Charlie", balance=-50000)
    db_session.add_all([alice, bob, charlie])
    await db_session.flush()

    # Get debts
    result = await get_debts(db_session, str(tenant.id))

    # Should show Bob owes Alice 50k, Charlie owes Alice 50k
    assert "Bob" in result
    assert "Charlie" in result
    assert "Alice" in result
    assert "50,000" in result


@pytest.mark.asyncio
async def test_get_monthly_report_breakdown(db_session):
    """Test that get_monthly_report returns monthly breakdown."""
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember
    from app.models.payment import Payment

    # Create tenant and member
    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(member)
    await db_session.flush()

    # Add payment
    payment = Payment(
        tenant_id=tenant.id,
        member_id=member.id,
        amount=100000,
        source="cash",
        status="verified",
    )
    db_session.add(payment)
    await db_session.flush()

    # Get monthly report
    result = await get_monthly_report(db_session, str(tenant.id))

    # Should show current month with payment
    assert "100,000" in result
