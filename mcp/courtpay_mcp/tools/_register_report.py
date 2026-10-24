"""MCP tools for the report domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.report_tools``.
"""

from courtpay_mcp.server import current_db, mcp
from courtpay_mcp.tenant_context import get_tenant_id
from courtpay_mcp.tools import report_tools





@mcp.tool()
async def get_summary() -> dict:
    """Get a high-level summary of group finances for the current tenant.

    Returns:
        Structured dict: {success, message, data: {total_topups, total_cash_outs,
        total_transfers, categories: [{category, total_amount, count}]}}.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await report_tools.get_summary(db, tenant_id)


@mcp.tool()
async def get_debts() -> dict:
    """Get a report of simplified debt relationships.

    Uses a simplification algorithm to minimize the number of actual payments needed
    to clear all debts within the group.

    Returns:
        Structured dict: {success, message, data: {debts: [{from_name, to_name, amount,
        from_member_id, to_member_id}]}}.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await report_tools.get_debts(db, tenant_id)


@mcp.tool()
async def get_monthly_report() -> dict:
    """Get a monthly chronological breakdown of all group financial activity.

    Returns:
        Structured dict: {success, message, data: {months: [{month, topups, cash_outs,
        transfers}]}}.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await report_tools.get_monthly_report(db, tenant_id)
