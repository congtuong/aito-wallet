"""MCP tools for the report domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.report_tools``.
"""

from courtpay_mcp.server import current_db
from courtpay_mcp.tools._registration import mcp_tool
from courtpay_mcp.tenant_context import get_tenant_id
from courtpay_mcp.tools import report_tools





@mcp_tool
async def get_summary() -> dict:
    """Get a high-level summary of group finances for the current tenant.

    Returns:
        Structured dict: {success, message, data: {total_topups, total_cash_outs,
        total_cash_outs_unsettled, cash_outs_unsettled_count, total_transfers,
        categories: [{category, total_amount, count}]}}. ``total_transfers``
        counts completed member-to-member transfers only (topups excluded).
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await report_tools.get_summary(db, tenant_id)


@mcp_tool
async def get_monthly_report() -> dict:
    """Get a monthly chronological breakdown of all group financial activity.

    Returns:
        Structured dict: {success, message, data: {months: [{month, topups, cash_outs,
        cash_outs_unsettled, transfers}]}}. ``transfers`` counts completed
        member-to-member transfers only (topups excluded).
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await report_tools.get_monthly_report(db, tenant_id)
