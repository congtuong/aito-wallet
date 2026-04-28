"""FastMCP server with code-enforced tenant isolation.

All tools receive tenant_id from middleware-injected context, NOT as parameters.
This makes it impossible for an LLM agent to access another tenant's data,
even through prompt injection.
"""
from contextlib import asynccontextmanager

from mcp.server.fastmcp import FastMCP
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.routing import Route
from http import HTTPStatus
from mcp.server.streamable_http import StreamableHTTPServerTransport
from mcp.types import JSONRPCResponse, JSONRPCError, CallToolResult

from app.config import settings
from app.database import async_session
from app.middleware import ApiKeyMiddleware
from app.tenant_context import get_tenant_id, get_auth_token
from app.tools import member_tools, expense_tools, transfer_tools, report_tools, payment_tools


# Create FastMCP server
mcp = FastMCP("badminton-tools")


# Re-implementing robust monkeypatches to force JSON mode and correct status codes.
# This is necessary because SSE-based tool calls send headers (200 OK) before the tool executes.
# By forcing JSON mode for tool calls, we can wait for the result and set 400 if it fails.

_original_create_json_response = StreamableHTTPServerTransport._create_json_response
_original_handle_request = StreamableHTTPServerTransport.handle_request


async def _patched_handle_request(self, scope, receive, send):
    # Force JSON response mode for all POST requests (tool calls) to ensure status codes are respected.
    if scope.get("method") == "POST":
        self.is_json_response_enabled = True
        self._is_json_response_enabled = True
    return await _original_handle_request(self, scope, receive, send)


def _patched_create_json_response(self, response_message, status_code=HTTPStatus.OK, headers=None):
    if response_message and status_code == HTTPStatus.OK:
        # Check for errors in the response message
        is_error = False

        # 1. Standard JSON-RPC error object
        if hasattr(response_message, "root") and isinstance(response_message.root, JSONRPCError):
            is_error = True
        # 2. MCP tool execution error (isError: true in result)
        elif hasattr(response_message, "root") and isinstance(response_message.root, JSONRPCResponse):
            result = response_message.root.result
            if hasattr(result, "isError") and result.isError:
                is_error = True
            elif isinstance(result, dict) and result.get("isError"):
                is_error = True
            elif hasattr(result, "get") and result.get("isError"):
                is_error = True

        if is_error:
            status_code = HTTPStatus.BAD_REQUEST

    return _original_create_json_response(self, response_message, status_code, headers)


StreamableHTTPServerTransport.handle_request = _patched_handle_request
StreamableHTTPServerTransport._create_json_response = _patched_create_json_response


@asynccontextmanager
async def get_db():
    """Get database session for MCP tools."""
    async with async_session() as session:
        yield session


# ===== MEMBER TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def list_members() -> str:
    """List all members with their current balances.

    Retrieves a list of all members (real and ghost) associated with the current tenant,
    showing their unique ID, name, and current financial balance.

    Returns:
        Formatted multi-line string. Each line showing:
        - Member Name
        - Member ID (UUID)
        - Current balance (e.g., '50,000 VND' or 'OWES 20,000 VND')
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await member_tools.list_members(db, tenant_id)


@mcp.tool()
async def get_balance(name: str) -> str:
    """Get the current balance for a specific member by name or ID.

    Args:
        name: The member's name or their UUID string.

    Returns:
        A human-readable string indicating the member's name and their current balance.
        Positive values indicate they are owed money; negative values indicate they owe money.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await member_tools.get_balance(db, tenant_id, name)


@mcp.tool()
async def add_member(name: str) -> str:
    """Add a new 'ghost member' to the group.

    A ghost member is a person tracked for balance purposes who doesn't have an individual
    account/login for the system. Useful for tracking irregular participants.

    Args:
        name: The display name of the new member.
    """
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

    This tool handles the logic of dividing a total amount among multiple participants
    using different mathematical split strategies. It creates an 'OPEN' expense that
    must be closed later to actually update member balances.

    Args:
        created_by_name: Name/ID of the member creating the record.
        paid_by_name: Name/ID of the member who physically paid the bill.
        title: Short descriptive title (e.g., 'Badminton Court Booking').
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'.
        total_amount: Total amount in VND (e.g., 200000).
        split_type: Strategy for dividing costs:
            - 'equal': Divides total equally among all participants (handles VND rounding).
            - 'custom': Each participant is assigned a specific VND amount.
            - 'percentage': Each participant is assigned a percentage (total must sum to 100).
        participant_names: List of member names/IDs involved in the expense.
        custom_splits: Required for 'custom' or 'percentage' splits.
            Example for 'custom': {"Member A": 150000, "Member B": 50000}
            Example for 'percentage': {"Member A": 75, "Member B": 25}
        notes: Optional extra details about the expense.

    Returns:
        Confirmation message with the computed share breakdown for each participant.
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
    """Create a complex expense with multiple different line items (invoice-style).

    Useful when one payment covers multiple different things (e.g., shuttlecocks + court fees)
    where different groups of people might be sharing different items.

    Args:
        created_by_name: Name/ID of the member creating the record.
        paid_by_name: Name/ID of the member who physically paid.
        line_items: List of dictionary objects. Each must have:
            - 'description': (str) What this item is.
            - 'unit_price': (int) Price per unit in VND.
            - 'quantity': (int, optional) Default is 1.
            - 'participant_names': (list, optional) Override default participants for this line.
            - 'split_type': (str, optional) Override default split type for this line.
            - 'custom_splits': (dict, optional) Override default splits for this line.
        split_type: Default split strategy ('equal', 'custom', 'percentage') if not specified on lines.
        participant_names: Default participants if not specified on individual lines.
        category: Overall category (default 'other').
        title: Optional title. Defaults to the description of the first line item.
        custom_splits: Default split details if not specified on lines.
        notes: Optional additional context.

    Returns:
        Detailed confirmation with line-by-line breakdown and total shares.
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
    """Validate a cash-out draft without actually saving it to the database.

    Perform a 'dry run' to check if participants exist, if the split math adds up correctly,
    and what the final amounts would be.

    Returns:
        A dictionary containing:
        - 'ok': boolean, true if valid.
        - 'errors': list of strings explaining why it's invalid.
        - 'missing_members': list of names that couldn't be resolved.
        - 'computed_total': final total amount.
        - 'normalized_draft': the data as it would be sent to creation tools.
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
    """List all expenses (cash-outs) for the current tenant.

    Shows historical and active expenses, their categories, total amounts, and statuses.

    Returns:
        Formatted multi-line list. 'OPEN' expenses are pending; 'CLOSED' are finalized.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await expense_tools.list_expenses(db, tenant_id)


@mcp.tool()
async def close_expense(cash_out_id: str) -> str:
    """Finalize an expense, update member balances, and create settlement transfers.

    This tool takes an 'OPEN' expense and closes it.
    Side Effects:
    - Sets expense status to 'CLOSED'.
    - Automatically creates 'Pending' transfers from each participant to the payer.
    - Recalculates the affected members' net balances based on these new transfers.

    Args:
        cash_out_id: The unique UUID of the expense to close.

    Returns:
        Confirmation message.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await expense_tools.close_expense(db, cash_out_id, tenant_id)


@mcp.tool()
async def update_expense_payer(cash_out_id: str, new_paid_by_name: str) -> str:
    """Change the member who paid for an open expense.

    Args:
        cash_out_id: The expense/cash out UUID
        new_paid_by_name: Name or ID of the newly assigned payer

    Returns:
        Confirmation message
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await expense_tools.update_expense_payer(db, tenant_id, cash_out_id, new_paid_by_name)


# ===== TRANSFER TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def create_transfer(
    from_name: str,
    to_name: str,
    amount: int,
    description: str | None = None,
    created_by_name: str | None = None,
) -> str:
    """Create a direct money transfer between two members.

    Use this for direct payments (e.g., Member A paying back Member B for a coffee)
    rather than shared group expenses.

    Args:
        from_name: Name/ID of the member sending the money.
        to_name: Name/ID of the member receiving the money.
        amount: Amount in VND (integer).
        description: Optional context (e.g., 'Pay back for lunch').
        created_by_name: Optional creator name. Defaults to the sender.

    Returns:
        Confirmation message. Transfers are created with 'Completed' status immediately.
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
    """List all financial transfers for the current tenant.

    Includes both direct transfers and settlement transfers generated from expenses.

    Returns:
        Formatted multi-line list of all transactions.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await transfer_tools.list_transfers(db, tenant_id)


# ===== REPORT TOOLS (NO tenant_id parameter) =====


@mcp.tool()
async def get_summary() -> str:
    """Get a high-level summary of group finances for the current tenant.

    Returns:
        A report showing:
        - Total top-ups (money coming into the group).
        - Total cash outs (money spent).
        - Total internal transfers.
        - Breakdown of spending by category (Booking, Ministop, etc.).
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await report_tools.get_summary(db, tenant_id)


@mcp.tool()
async def get_debts() -> str:
    """Get a report of simplified debt relationships.

    Uses a simplification algorithm to minimize the number of actual payments needed
    to clear all debts within the group.

    Returns:
        List of 'Who owes how much to whom' (e.g., 'Alice owes Bob: 50,000 VND').
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await report_tools.get_debts(db, tenant_id)


@mcp.tool()
async def get_monthly_report() -> str:
    """Get a monthly chronological breakdown of all group financial activity.

    Returns:
        A report grouped by month showing total incoming and outgoing funds.
    """
    tenant_id = get_tenant_id()
    async with get_db() as db:
        return await report_tools.get_monthly_report(db, tenant_id)


# ===== PAYMENT TOOLS (BACKEND-PROXIED, AUTH REQUIRED) =====


@mcp.tool()
async def generate_bank_transfer_qr(transfer_id: str, bank_config_id: str | None = None) -> dict:
    """Generate a bank transfer (VietQR) image/data for a pending transfer.

    Used when a member wants to pay a debt via bank transfer.

    Args:
        transfer_id: The UUID of the pending transfer record.
        bank_config_id: Optional specific bank account configuration to use.

    Returns:
        Dictionary containing QR data and payment instructions.
    """
    tenant_id = get_tenant_id()
    auth_token = get_auth_token()
    return await payment_tools.generate_bank_transfer_qr(
        tenant_id=tenant_id,
        auth_token=auth_token,
        transfer_id=transfer_id,
        bank_config_id=bank_config_id,
    )


@mcp.tool()
async def request_payment_review(payment_id: str) -> dict:
    """Signal that a payment has been made and is ready for the receiver to review.

    Args:
        payment_id: The UUID of the transfer/payment record.

    Returns:
        Updated payment status.
    """
    tenant_id = get_tenant_id()
    auth_token = get_auth_token()
    return await payment_tools.request_payment_review(tenant_id, auth_token, payment_id)


@mcp.tool()
async def approve_payment_review(payment_id: str) -> dict:
    """Approve a payment after verifying the money has been received.

    Args:
        payment_id: The UUID of the transfer/payment record.

    Returns:
        Updated status. Approval move the transfer to 'Completed' status.
    """
    tenant_id = get_tenant_id()
    auth_token = get_auth_token()
    return await payment_tools.approve_payment_review(tenant_id, auth_token, payment_id)


@mcp.tool()
async def reject_payment_review(payment_id: str) -> dict:
    """Reject a payment if the money was not received or the amount is wrong.

    Args:
        payment_id: The UUID of the transfer/payment record.

    Returns:
        Updated status.
    """
    tenant_id = get_tenant_id()
    auth_token = get_auth_token()
    return await payment_tools.reject_payment_review(tenant_id, auth_token, payment_id)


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
