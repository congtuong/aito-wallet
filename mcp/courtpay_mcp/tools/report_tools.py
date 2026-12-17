"""MCP views of the backend's financial reports."""

from datetime import date

from courtpay_mcp import backend
from courtpay_mcp.tools._response import ok


async def get_summary(tenant_id: str) -> dict:
    """Get the tenant's totals and closed expense categories."""
    report = await backend.request(
        "GET", f"/api/tenants/{tenant_id}/reports/summary", tenant_id=tenant_id
    )
    topups = report["total_payments"]
    closed = report["total_cash_outs"]
    transfers = report["total_transfers"]
    unsettled = report["cash_outs_unsettled_amount"]
    count = report["cash_outs_unsettled_count"]
    return ok(
        f"Topups: {topups:,}, Cash outs closed: {closed:,}, "
        f"Cash outs not closed: {unsettled:,} ({count}), Transfers: {transfers:,} VND",
        {
            "total_topups": topups,
            "total_cash_outs": closed,
            "total_transfers": transfers,
            "pending_cash_outs_count": report["pending_cash_outs_count"],
            "pending_cash_outs_amount": report["pending_cash_outs_amount"],
            "unsettled_cash_outs_count": count,
            "total_unsettled_amount": unsettled,
            # Existing MCP consumers use the names in the registered tool schema.
            "cash_outs_unsettled_count": count,
            "total_cash_outs_unsettled": unsettled,
            "categories": report["by_category"],
        },
    )


async def get_monthly_report(tenant_id: str) -> dict:
    """Get the backend's chronological monthly breakdown."""
    report = await backend.request(
        "GET", f"/api/tenants/{tenant_id}/reports/monthly", tenant_id=tenant_id
    )
    months = [
        {
            "month": date.fromisoformat(row["month"]).strftime("%B %Y"),
            "topups": row["total_payments"],
            "cash_outs": row["total_cash_outs"],
            "cash_outs_unsettled": row["total_cash_outs_unsettled"],
            "transfers": row["total_transfers"],
        }
        for row in report
    ]
    return ok(
        f"Monthly report: {len(months)} month(s)" if months else "No monthly data found",
        {"months": months},
    )
