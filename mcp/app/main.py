"""FastMCP server with code-enforced tenant isolation.

All tools receive tenant_id from middleware-injected context, NOT as parameters.
This makes it impossible for an LLM agent to access another tenant's data,
even through prompt injection.
"""
from contextlib import asynccontextmanager

from mcp.server.fastmcp import FastMCP
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.config import settings
from app.database import async_session
from app.middleware import ApiKeyMiddleware
from app.tenant_context import get_tenant_id
from app.tools import member_tools, expense_tools, transfer_tools, report_tools


# Create FastMCP server
mcp = FastMCP("badminton-tools")


@asynccontextmanager
async def get_db():
    """Get database session for MCP tools."""
    async with async_session() as session:
        yield session


# ===== MEMBER TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def list_members() -> str:
    """List all members with their current balances.

    Tenant context is injected via middleware — not a parameter.
    The LLM cannot specify which tenant to query.

    Returns:
        Formatted list of members with balances in VND
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await member_tools.list_members(db, tenant_id)


@mcp.tool()
async def get_balance(name: str) -> str:
    """Get the current balance for a specific member.

    Args:
        name: The member name

    Returns:
        Formatted balance in VND
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await member_tools.get_balance(db, tenant_id, name)


@mcp.tool()
async def add_member(name: str) -> str:
    """Add a new ghost member to the current tenant."""
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await member_tools.add_member(db, tenant_id, name)


# ===== EXPENSE TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def create_expense(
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
    tenant_id = get_tenant_id()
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
async def create_multi_line_expense(
    created_by_name: str,
    paid_by_name: str,
    line_items: list[dict],
    split_type: str,
    participant_names: list[str],
    category: str = "other",
    title: str | None = None,
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> str:
    """Create an expense with multiple line items (invoice-style).

    Args:
        created_by_name: Name of member creating the expense
        paid_by_name: Name of member who paid
        line_items: List of dicts with keys: description, quantity, unit_price,
            and optional line-level overrides: participant_names, split_type, custom_splits
        split_type: One of 'equal', 'custom', 'percentage'
        participant_names: Default list of participant names when a line does not define its own
        category: Expense category (default 'other')
        title: Optional title (auto-generated from first line item if omitted)
        custom_splits: Default split config for lines using custom/percentage without overrides
        notes: Optional notes

    Returns:
        Confirmation message with line items and share breakdown
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await expense_tools.create_multi_line_expense(
            db,
            tenant_id,
            created_by_name,
            paid_by_name,
            line_items,
            split_type,
            participant_names,
            category,
            custom_splits,
            notes,
            title,
        )


@mcp.tool()
async def create_cash_out(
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
    """Alias for create_expense using cash-out terminology."""
    return await create_expense(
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
async def validate_cash_out(
    created_by_name: str,
    paid_by_name: str,
    category: str,
    split_type: str = "equal",
    participant_names: list[str] | None = None,
    title: str | None = None,
    total_amount: int | None = None,
    line_items: list[dict] | None = None,
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> dict:
    """Validate a cash-out draft without mutating data.

    Returns a structured result with missing members, computed totals,
    validation errors, and a normalized draft payload.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await expense_tools.validate_cash_out(
            db,
            tenant_id,
            created_by_name=created_by_name,
            paid_by_name=paid_by_name,
            category=category,
            split_type=split_type,
            participant_names=participant_names,
            title=title,
            total_amount=total_amount,
            line_items=line_items,
            custom_splits=custom_splits,
            notes=notes,
        )


@mcp.tool()
async def create_multi_line_cash_out(
    created_by_name: str,
    paid_by_name: str,
    line_items: list[dict],
    split_type: str,
    participant_names: list[str],
    category: str = "other",
    title: str | None = None,
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> str:
    """Alias for create_multi_line_expense using cash-out terminology."""
    return await create_multi_line_expense(
        created_by_name,
        paid_by_name,
        line_items,
        split_type,
        participant_names,
        category,
        title,
        custom_splits,
        notes,
    )


@mcp.tool()
async def list_expenses() -> str:
    """List all expenses for the current tenant.

    Returns:
        Formatted list of expenses with status
    """
    tenant_id = get_tenant_id()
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
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await expense_tools.close_expense(db, cash_out_id, tenant_id)


# ===== TRANSFER TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def create_transfer(
    from_name: str,
    to_name: str,
    amount: int,
    description: str | None = None,
    created_by_name: str | None = None,
) -> str:
    """Create a money transfer between members and update balances.

    Args:
        from_name: Name of member sending money
        to_name: Name of member receiving money
        amount: Amount in VND (integer)
        description: Optional description
        created_by_name: Name of member creating the transfer (defaults to sender)

    Returns:
        Confirmation message
    """
    tenant_id = get_tenant_id()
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
async def list_transfers() -> str:
    """List all transfers for the current tenant.

    Returns:
        Formatted list of transfers
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await transfer_tools.list_transfers(db, tenant_id)


# ===== REPORT TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def get_summary() -> str:
    """Get summary report with totals by category.

    Returns:
        Formatted summary report
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await report_tools.get_summary(db, tenant_id)


@mcp.tool()
async def get_debts() -> str:
    """Get simplified debt report showing who owes whom.

    Returns:
        Formatted debt report with simplified relationships
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await report_tools.get_debts(db, tenant_id)


@mcp.tool()
async def get_monthly_report() -> str:
    """Get monthly breakdown of payments, expenses, and transfers.

    Returns:
        Formatted monthly report
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await report_tools.get_monthly_report(db, tenant_id)


async def health_check(request):
    """Health check endpoint that bypasses auth."""
    return JSONResponse({"status": "healthy", "service": "badminton-mcp"})


# Use FastMCP's streamable-http app directly so its lifespan (task group) initializes.
# Starlette mount() does NOT propagate lifespan events to sub-apps, causing
# "Task group is not initialized" errors. Instead, add our health route and
# API-key middleware directly to the MCP app.
_mcp_app = mcp.streamable_http_app()
_mcp_app.router.routes.insert(0, Route("/health", health_check))
_mcp_app.add_middleware(ApiKeyMiddleware)


async def value_error_handler(request, exc):
    """Handle ValueErrors (validation/logic failures) with 400 Bad Request."""
    return JSONResponse(
        status_code=400,
        content={"error": str(exc), "type": "bad_request"}
    )


async def general_exception_handler(request, exc):
    """Handle all other unexpected exceptions with 500 Internal Server Error."""
    return JSONResponse(
        status_code=500,
        content={"error": "An unexpected error occurred", "detail": str(exc)}
    )

_mcp_app.add_exception_handler(ValueError, value_error_handler)
_mcp_app.add_exception_handler(Exception, general_exception_handler)

app = _mcp_app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=settings.MCP_PORT,
    )
