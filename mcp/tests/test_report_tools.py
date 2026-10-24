"""TDD tests for report tools — structured JSON responses."""
import uuid
import pytest
from courtpay_mcp.tools.report_tools import get_summary, get_debts, get_monthly_report


@pytest.mark.asyncio
async def test_get_summary_totals(db_session):
    """get_summary returns {success, data: {total_topups, total_cash_outs, categories}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(member)
    await db_session.flush()

    topup = Transfer(
        tenant_id=tenant.id, from_member_id=None, to_member_id=member.id,
        amount=100000, status="completed", source="manual", created_by=member.id,
    )
    db_session.add(topup)

    cash_out = CashOut(
        tenant_id=tenant.id, created_by=member.id, paid_by=member.id,
        title="Booking", category="booking", total_amount=60000, status="closed",
    )
    db_session.add(cash_out)
    await db_session.flush()

    line_item = CashOutLineItem(
        cash_out_id=cash_out.id, description="Booking",
        quantity=1, unit_price=60000, amount=60000, sort_order=0,
    )
    db_session.add(line_item)
    await db_session.flush()

    split = CashOutLineSplit(
        cash_out_line_item_id=line_item.id, member_id=member.id, share_amount=60000,
    )
    db_session.add(split)
    await db_session.flush()

    result = await get_summary(db_session, str(tenant.id))

    assert result["success"] is True
    assert result["data"]["total_topups"] == 100000
    assert result["data"]["total_cash_outs"] == 60000
    assert len(result["data"]["categories"]) == 1
    assert result["data"]["categories"][0]["category"] == "booking"


@pytest.mark.asyncio
async def test_get_debts_simplification(db_session):
    """get_debts returns {success, data: {debts: [{from_name, to_name, amount}]}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=100000)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=-50000)
    charlie = TenantMember(tenant_id=tenant.id, name="Charlie", balance=-50000)
    db_session.add_all([alice, bob, charlie])
    await db_session.flush()

    result = await get_debts(db_session, str(tenant.id))

    assert result["success"] is True
    debts = result["data"]["debts"]
    assert len(debts) == 2
    names = {(d["from_name"], d["to_name"]) for d in debts}
    assert ("Bob", "Alice") in names
    assert ("Charlie", "Alice") in names
    assert all(d["amount"] == 50000 for d in debts)


@pytest.mark.asyncio
async def test_get_monthly_report_breakdown(db_session):
    """get_monthly_report returns {success, data: {months: [{month, topups, ...}]}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(member)
    await db_session.flush()

    topup = Transfer(
        tenant_id=tenant.id, from_member_id=None, to_member_id=member.id,
        amount=100000, status="completed", source="manual", created_by=member.id,
    )
    db_session.add(topup)
    await db_session.flush()

    result = await get_monthly_report(db_session, str(tenant.id))

    assert result["success"] is True
    assert len(result["data"]["months"]) >= 1
    month = result["data"]["months"][0]
    assert month["topups"] == 100000
    assert "month" in month
