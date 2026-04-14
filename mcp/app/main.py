"""FastMCP server for badminton court management."""
from contextlib import asynccontextmanager
from mcp.server.fastmcp import FastMCP
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import async_session
from app.tools import member_tools, expense_tools, transfer_tools, report_tools


# Create FastMCP server
mcp = FastMCP("badminton-tools")


@asynccontextmanager
async def get_db():
    """Get database session for MCP tools."""
    async with async_session() as session:
        yield session


# Register member tools
@mcp.tool()
async def list_members(tenant_id: str) -> str:
    """List all members with their current balances.

    Args:
        tenant_id: The tenant UUID

    Returns:
        Formatted list of members with balances in VND
    """
    async with get_db() as db:
        return await member_tools.list_members(db, tenant_id)


@mcp.tool()
async def get_balance(tenant_id: str, name: str) -> str:
    """Get the current balance for a specific member.

    Args:
        tenant_id: The tenant UUID
        name: The member name

    Returns:
        Formatted balance in VND
    """
    async with get_db() as db:
        return await member_tools.get_balance(db, tenant_id, name)


# Register expense tools
@mcp.tool()
async def create_expense(
    tenant_id: str,
    created_by_name: str,
    paid_by_name: str,
    title: str,
    category: str,
    total_amount: int,
    split_type: str,
    participant_names: list[str],
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> str:
    """Create a shared expense with automatic split calculation.

    Args:
        tenant_id: The tenant UUID
        created_by_name: Name of member creating the expense
        paid_by_name: Name of member who paid
        title: Expense description
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'
        total_amount: Total expense amount in VND (integer)
        split_type: One of 'equal', 'custom', 'percentage'
        participant_names: List of participant names
        custom_splits: For 'custom': dict of name -> amount
                       For 'percentage': dict of name -> percentage
        notes: Optional notes

    Returns:
        Confirmation message with share breakdown
    """
    async with get_db() as db:
        return await expense_tools.create_expense(
            db,
            tenant_id,
            created_by_name,
            paid_by_name,
            title,
            category,
            total_amount,
            split_type,
            participant_names,
            custom_splits,
            notes,
        )


@mcp.tool()
async def list_expenses(tenant_id: str) -> str:
    """List all expenses for a tenant.

    Args:
        tenant_id: The tenant UUID

    Returns:
        Formatted list of expenses with status
    """
    async with get_db() as db:
        return await expense_tools.list_expenses(db, tenant_id)


@mcp.tool()
async def close_expense(cash_out_id: str) -> str:
    """Close an expense and update member balances.

    Args:
        cash_out_id: The expense/cash out UUID

    Returns:
        Confirmation message
    """
    async with get_db() as db:
        return await expense_tools.close_expense(db, cash_out_id)


# Register transfer tools
@mcp.tool()
async def create_transfer(
    tenant_id: str,
    from_name: str,
    to_name: str,
    amount: int,
    description: str | None = None,
    created_by_name: str | None = None,
) -> str:
    """Create a money transfer between members and update balances.

    Args:
        tenant_id: The tenant UUID
        from_name: Name of member sending money
        to_name: Name of member receiving money
        amount: Amount in VND (integer)
        description: Optional description
        created_by_name: Name of member creating the transfer (defaults to sender)

    Returns:
        Confirmation message
    """
    async with get_db() as db:
        return await transfer_tools.create_transfer(
            db,
            tenant_id,
            from_name,
            to_name,
            amount,
            description,
            created_by_name,
        )


@mcp.tool()
async def list_transfers(tenant_id: str) -> str:
    """List all transfers for a tenant.

    Args:
        tenant_id: The tenant UUID

    Returns:
        Formatted list of transfers
    """
    async with get_db() as db:
        return await transfer_tools.list_transfers(db, tenant_id)


# Register report tools
@mcp.tool()
async def get_summary(tenant_id: str) -> str:
    """Get summary report with totals by category.

    Args:
        tenant_id: The tenant UUID

    Returns:
        Formatted summary report
    """
    async with get_db() as db:
        return await report_tools.get_summary(db, tenant_id)


@mcp.tool()
async def get_debts(tenant_id: str) -> str:
    """Get simplified debt report showing who owes whom.

    Args:
        tenant_id: The tenant UUID

    Returns:
        Formatted debt report with simplified relationships
    """
    async with get_db() as db:
        return await report_tools.get_debts(db, tenant_id)


@mcp.tool()
async def get_monthly_report(tenant_id: str) -> str:
    """Get monthly breakdown of payments, expenses, and transfers.

    Args:
        tenant_id: The tenant UUID

    Returns:
        Formatted monthly report
    """
    async with get_db() as db:
        return await report_tools.get_monthly_report(db, tenant_id)


if __name__ == "__main__":
    # Configure host/port via settings, then run with SSE transport
    mcp.settings.host = "0.0.0.0"
    mcp.settings.port = 8002
    mcp.run(transport="sse")
