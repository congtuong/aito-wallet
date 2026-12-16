"""TDD tests for report tools — structured JSON responses."""
import uuid
import pytest
from courtpay_mcp.tools.report_tools import get_summary, get_monthly_report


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
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([member, bob])
    await db_session.flush()

    topup = Transfer(
        tenant_id=tenant.id, from_member_id=None, to_member_id=member.id,
        amount=100000, status="completed", source="manual", created_by=member.id,
    )
    db_session.add(topup)
    db_session.add(
        Transfer(
            tenant_id=tenant.id, from_member_id=member.id, to_member_id=bob.id,
            amount=30000, status="completed", source="manual", created_by=member.id,
        )
    )
    db_session.add(
        Transfer(
            tenant_id=tenant.id, from_member_id=member.id, to_member_id=bob.id,
            amount=20000, status="pending", source="manual", created_by=member.id,
        )
    )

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

    # Cancelled money must not inflate the flow, and an expense still open is
    # spending the summary has to surface next to the closed one.
    db_session.add(
        Transfer(
            tenant_id=tenant.id, from_member_id=member.id, to_member_id=member.id,
            amount=50000, status="cancelled", source="manual", created_by=member.id,
        )
    )
    db_session.add(
        CashOut(
            tenant_id=tenant.id, created_by=member.id, paid_by=member.id,
            title="Court rent", category="court", total_amount=40000, status="open",
        )
    )
    await db_session.flush()

    result = await get_summary(db_session, str(tenant.id))

    assert result["success"] is True
    assert result["data"]["total_topups"] == 100000
    assert result["data"]["total_cash_outs"] == 60000
    assert len(result["data"]["categories"]) == 1
    assert result["data"]["categories"][0]["category"] == "booking"
    # Transfers count completed member-to-member movement only: topups are
    # already in total_topups, and pending/cancelled transfers are excluded.
    assert result["data"]["total_transfers"] == 30000
    assert result["data"]["total_cash_outs_unsettled"] == 40000
    assert result["data"]["cash_outs_unsettled_count"] == 1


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
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([member, bob])
    await db_session.flush()

    topup = Transfer(
        tenant_id=tenant.id, from_member_id=None, to_member_id=member.id,
        amount=100000, status="completed", source="manual", created_by=member.id,
    )
    db_session.add(topup)
    db_session.add(
        Transfer(
            tenant_id=tenant.id, from_member_id=member.id, to_member_id=bob.id,
            amount=30000, status="completed", source="manual", created_by=member.id,
        )
    )
    await db_session.flush()

    result = await get_monthly_report(db_session, str(tenant.id))

    assert result["success"] is True
    assert len(result["data"]["months"]) >= 1
    month = result["data"]["months"][0]
    assert month["topups"] == 100000
    assert month["transfers"] == 30000
    assert "month" in month


@pytest.mark.asyncio
async def test_monthly_report_counts_unsettled_and_skips_cancelled(db_session):
    """A month reports open expenses next to closed ones and ignores cancels."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.models.cash_out import CashOut

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([member, bob])
    await db_session.flush()

    db_session.add_all(
        [
            Transfer(
                tenant_id=tenant.id, from_member_id=None, to_member_id=member.id,
                amount=100000, status="completed", source="manual", created_by=member.id,
            ),
            Transfer(
                tenant_id=tenant.id, from_member_id=member.id, to_member_id=bob.id,
                amount=30000, status="completed", source="manual", created_by=member.id,
            ),
            Transfer(
                tenant_id=tenant.id, from_member_id=member.id, to_member_id=bob.id,
                amount=20000, status="pending", source="manual", created_by=member.id,
            ),
            Transfer(
                tenant_id=tenant.id, from_member_id=member.id, to_member_id=member.id,
                amount=50000, status="cancelled", source="manual", created_by=member.id,
            ),
            CashOut(
                tenant_id=tenant.id, created_by=member.id, paid_by=member.id,
                title="Booking", category="booking", total_amount=60000, status="closed",
            ),
            CashOut(
                tenant_id=tenant.id, created_by=member.id, paid_by=member.id,
                title="Court", category="court", total_amount=40000, status="open",
            ),
        ]
    )
    await db_session.flush()

    months = (await get_monthly_report(db_session, str(tenant.id)))["data"]["months"]

    assert len(months) == 1
    month = months[0]
    assert month["cash_outs"] == 60000
    assert month["cash_outs_unsettled"] == 40000
    assert month["transfers"] == 30000
