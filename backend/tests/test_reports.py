"""Tests for reporting service."""
import uuid
from datetime import date, datetime

import pytest

from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.models.transfer import Transfer
from courtpay.models.tenant_member import TenantMember
from courtpay.services.reporting.export import export_to_csv
from courtpay.services.reporting.service import ReportingService


async def _add_closed_cash_out(
    db_session,
    *,
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    title: str,
    category: str,
    amount: int,
) -> None:
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=member_id,
        paid_by=member_id,
        title=title,
        category=category,
        total_amount=amount,
        status="closed",
    )
    db_session.add(cash_out)
    await db_session.flush()

    line_item = CashOutLineItem(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        description=title,
        quantity=1,
        unit_price=amount,
        amount=amount,
        sort_order=0,
    )
    db_session.add(line_item)
    await db_session.flush()
    db_session.add(
        CashOutLineSplit(
            id=uuid.uuid4(),
            cash_out_line_item_id=line_item.id,
            member_id=member_id,
            share_amount=amount,
        )
    )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_summary_totals_by_category(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    db_session.add(
        TenantMember(
            id=member_id,
            tenant_id=tenant_id,
            name="Test User",
            balance=0,
            joined_at=datetime.now(),
        )
    )
    # Create topup transfers (from_member_id=None)
    db_session.add_all(
        [
            Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                from_member_id=None,
                to_member_id=member_id,
                amount=500_000,
                created_by=member_id,
                status="completed",
                settlement_method="manual",
                source="cash",
            ),
            Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                from_member_id=None,
                to_member_id=member_id,
                amount=300_000,
                created_by=member_id,
                status="completed",
                settlement_method="manual",
                source="sepay",
            ),
        ]
    )
    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        member_id=member_id,
        title="Court Booking",
        category="booking",
        amount=300_000,
    )
    await db_session.commit()

    summary = await ReportingService(db_session).summary(tenant_id)

    assert summary.total_payments == 800_000
    assert summary.total_cash_outs == 300_000
    assert summary.total_transfers == 0
    categories = {cat.category: cat for cat in summary.by_category}
    assert categories["booking"].total_amount == 300_000
    assert categories["booking"].count == 1


@pytest.mark.asyncio
@pytest.mark.integration
async def test_monthly_breakdown(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    db_session.add(
        TenantMember(
            id=member_id,
            tenant_id=tenant_id,
            name="Test User",
            balance=0,
            joined_at=datetime.now(),
        )
    )
    # Create topup transfers (from_member_id=None)
    db_session.add_all(
        [
            Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                from_member_id=None,
                to_member_id=member_id,
                amount=500_000,
                created_by=member_id,
                status="completed",
                settlement_method="manual",
                source="cash",
                created_at=datetime(2026, 1, 15, 10, 0, 0),
            ),
            Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                from_member_id=None,
                to_member_id=member_id,
                amount=300_000,
                created_by=member_id,
                status="completed",
                settlement_method="manual",
                source="sepay",
                created_at=datetime(2026, 2, 15, 10, 0, 0),
            ),
        ]
    )
    await db_session.commit()

    monthly = await ReportingService(db_session).monthly_breakdown(tenant_id)

    assert len(monthly) == 2
    assert monthly[0].month == date(2026, 1, 1)
    assert monthly[0].total_payments == 500_000
    assert monthly[1].month == date(2026, 2, 1)
    assert monthly[1].total_payments == 300_000


@pytest.mark.asyncio
@pytest.mark.integration
async def test_debt_report(db_session):
    tenant_id = uuid.uuid4()

    alice = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_id, name="Alice", balance=0, joined_at=datetime.now()
    )
    bob = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_id, name="Bob", balance=0, joined_at=datetime.now()
    )
    charlie = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_id, name="Charlie", balance=0, joined_at=datetime.now()
    )
    db_session.add_all([alice, bob, charlie])
    await db_session.flush()

    # Alice owes Bob 30k and Charlie 20k (pending transfers)
    db_session.add_all(
        [
            Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                from_member_id=alice.id,
                to_member_id=bob.id,
                amount=30_000,
                description="test",
                created_by=alice.id,
                status="pending",
                settlement_method="manual",
                source="manual",
            ),
            Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                from_member_id=alice.id,
                to_member_id=charlie.id,
                amount=20_000,
                description="test",
                created_by=alice.id,
                status="pending",
                settlement_method="manual",
                source="manual",
            ),
        ]
    )
    await db_session.commit()

    debts, total_count = await ReportingService(db_session).debts(tenant_id)

    assert total_count >= 1
    for debt in debts:
        assert debt.from_member_id
        assert debt.to_member_id
        assert debt.amount > 0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_export_csv(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    db_session.add(
        TenantMember(
            id=member_id,
            tenant_id=tenant_id,
            name="Test User",
            balance=0,
            joined_at=datetime.now(),
        )
    )
    # Create topup transfer
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=None,
            to_member_id=member_id,
            amount=500_000,
            created_by=member_id,
            status="completed",
            settlement_method="manual",
            source="cash",
        )
    )
    await db_session.commit()

    csv_data = await export_to_csv(db_session, tenant_id)
    assert isinstance(csv_data, str)
    assert len(csv_data) > 0
    # CSV should contain "Topup" for Transfer records with from_member_id=None
    assert "Topup" in csv_data


@pytest.mark.asyncio
@pytest.mark.integration
async def test_summary_no_data(db_session):
    tenant_id = uuid.uuid4()
    summary = await ReportingService(db_session).summary(tenant_id)
    assert summary.total_payments == 0
    assert summary.total_cash_outs == 0
    assert summary.total_transfers == 0
    assert len(summary.by_category) == 0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_debts_all_zero_balances(db_session):
    tenant_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                name="User1",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                name="User2",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )
    await db_session.commit()

    debts, total_count = await ReportingService(db_session).debts(tenant_id)
    assert len(debts) == 0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_summary_surfaces_pending_without_counting_them_as_spend(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    db_session.add(
        TenantMember(
            id=member_id,
            tenant_id=tenant_id,
            name="Pending User",
            balance=0,
            joined_at=datetime.now(),
        )
    )
    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        member_id=member_id,
        title="Approved",
        category="booking",
        amount=300_000,
    )
    db_session.add(
        CashOut(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            created_by=member_id,
            paid_by=member_id,
            title="Waiting",
            category="equipment",
            total_amount=200_000,
            status="pending_approval",
        )
    )
    await db_session.commit()

    summary = await ReportingService(db_session).summary(tenant_id)

    assert summary.total_cash_outs == 300_000
    assert summary.pending_cash_outs_count == 1
    assert summary.pending_cash_outs_amount == 200_000
    assert {cat.category for cat in summary.by_category} == {"booking"}
