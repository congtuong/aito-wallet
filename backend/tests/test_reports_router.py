"""Tests for the reports router.

These tests verify that the router endpoints work correctly.
"""

import uuid

import pytest


def test_reports_router_module_exists():
    """Test that the reports router module can be imported."""
    from courtpay.services.reporting.routes import router
    assert router is not None
    assert router.prefix == "/api/tenants/{tenant_id}/reports"
    assert "reports" in router.tags


def test_reports_router_endpoints_registered():
    """Test that all report endpoints are registered."""
    from courtpay.services.reporting.routes import router

    # Get all routes from the router
    routes = [route for route in router.routes]
    route_paths = [route.path for route in routes]

    # Check that expected endpoints exist (paths include the router prefix)
    assert "/api/tenants/{tenant_id}/reports/summary" in route_paths
    assert "/api/tenants/{tenant_id}/reports/monthly" in route_paths
    assert "/api/tenants/{tenant_id}/reports/debts" in route_paths
    assert "/api/tenants/{tenant_id}/reports/export" in route_paths


def test_reports_router_endpoint_functions_exist():
    """Test that all endpoint handler functions exist."""
    from courtpay.services.reporting.routes import (
        get_summary,
        get_monthly_breakdown,
        get_debts,
        export_data,
    )

    # Verify functions are callable
    assert callable(get_summary)
    assert callable(get_monthly_breakdown)
    assert callable(get_debts)
    assert callable(export_data)


@pytest.mark.asyncio
async def test_summary_service_integration(db_session):
    """Test the summary endpoint works via the service layer."""
    from courtpay.services.reporting.service import ReportingService
    from courtpay.models.tenant import Tenant

    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.commit()

    # Test the service directly
    service = ReportingService(db_session)
    summary = await service.summary(tenant.id)

    # Verify response structure
    assert hasattr(summary, "total_payments")
    assert hasattr(summary, "total_cash_outs")
    assert hasattr(summary, "total_transfers")
    assert hasattr(summary, "by_category")


@pytest.mark.asyncio
async def test_monthly_service_integration(db_session):
    """Test the monthly breakdown endpoint works via the service layer."""
    from courtpay.services.reporting.service import ReportingService
    from courtpay.models.tenant import Tenant

    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.commit()

    # Test the service directly
    service = ReportingService(db_session)
    monthly = await service.monthly_breakdown(tenant.id)

    # Verify response structure
    assert isinstance(monthly, list)


@pytest.mark.asyncio
async def test_debts_service_integration(db_session):
    """Test the debts endpoint uses pending transfers (not balances)."""
    from courtpay.services.reporting.service import ReportingService
    from courtpay.models.tenant import Tenant
    from courtpay.models.tenant_member import TenantMember
    from courtpay.models.transfer import Transfer
    from datetime import datetime

    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)

    member1 = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Alice",
        balance=0,
        joined_at=datetime.now(),
    )
    member2 = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Bob",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([member1, member2])
    await db_session.flush()

    # Create pending transfer A->B 50k
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        from_member_id=member1.id,
        to_member_id=member2.id,
        amount=50_000,
        description="test",
        created_by=member1.id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db_session.add(transfer)
    await db_session.commit()

    service = ReportingService(db_session)
    debts, total = await service.debts(tenant.id)

    assert total == 1
    assert len(debts) == 1
    assert debts[0].from_member_id == str(member1.id)
    assert debts[0].to_member_id == str(member2.id)
    assert debts[0].amount == 50_000


@pytest.mark.asyncio
async def test_debts_ignores_completed_transfers(db_session):
    """Completed transfers should not appear in debt report."""
    from courtpay.services.reporting.service import ReportingService
    from courtpay.models.tenant import Tenant
    from courtpay.models.tenant_member import TenantMember
    from courtpay.models.transfer import Transfer
    from datetime import datetime

    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)

    member1 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Alice", balance=0, joined_at=datetime.now()
    )
    member2 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", balance=0, joined_at=datetime.now()
    )
    db_session.add_all([member1, member2])
    await db_session.flush()

    completed = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        from_member_id=member1.id,
        to_member_id=member2.id,
        amount=50_000,
        description="test",
        created_by=member1.id,
        status="completed",
        settlement_method="manual",
        source="manual",
    )
    db_session.add(completed)
    await db_session.commit()

    service = ReportingService(db_session)
    debts, total = await service.debts(tenant.id)

    assert total == 0
    assert debts == []


@pytest.mark.asyncio
async def test_export_service_integration(db_session):
    """Test the export endpoint works via the service layer."""
    from courtpay.services.reporting.export import export_to_csv
    from courtpay.models.tenant import Tenant

    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.commit()

    # Test the service directly
    csv_data = await export_to_csv(db_session, tenant.id, "csv")

    # Verify response structure
    assert isinstance(csv_data, str)
    assert len(csv_data) > 0


@pytest.mark.asyncio
async def test_export_unsupported_format_service_integration(db_session):
    """Test that unsupported export format raises ValueError."""
    from courtpay.services.reporting.export import export_to_csv
    from courtpay.models.tenant import Tenant
    import pytest

    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.commit()

    # Test with unsupported format - should raise ValueError
    with pytest.raises(ValueError, match="Unsupported format"):
        await export_to_csv(db_session, tenant.id, "excel")


def test_monthly_statement_groups_by_a_literal_month():
    """SELECT and GROUP BY must share one literal expression.

    Two bind parameters for the month unit are distinct to PostgreSQL, which
    then rejects the SELECT expression as ungrouped. This is the query that
    made /reports/monthly return 500 against Postgres while passing on the
    SQLite test database.
    """
    from sqlalchemy.dialects import postgresql

    from courtpay.models.transfer import Transfer
    from courtpay.services.reporting.service import monthly_total_statement

    stmt = monthly_total_statement(
        Transfer,
        Transfer.amount,
        Transfer.tenant_id == uuid.uuid4(),
        Transfer.status == "completed",
    )
    sql = str(stmt.compile(dialect=postgresql.dialect()))

    assert "date_trunc('month', transfers.created_at)" in sql
    assert "GROUP BY date_trunc('month', transfers.created_at)" in sql
    assert sql.count("date_trunc('month', transfers.created_at)") == 2
