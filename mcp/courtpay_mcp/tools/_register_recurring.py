"""MCP tools for the recurring domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.recurring_tools``.
"""

from courtpay_mcp.server import current_db
from courtpay_mcp.tools._registration import mcp_tool
from courtpay_mcp.tenant_context import get_member_id, get_tenant_id
from courtpay_mcp.tools import recurring_tools


@mcp_tool
async def list_recurring(
    is_active: bool | None = None,
    category: str | None = None,
    title_search: str | None = None,
) -> dict:
    """List recurring expense templates for the group.

    Args:
        is_active: Filter by active status - true for active, false for paused.
        category: Filter by category.
        title_search: Case-insensitive partial match on template title.

    Returns:
        Structured response with recurring template list.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await recurring_tools.list_recurring(
            db, tenant_id, is_active, category, title_search
        )


@mcp_tool
async def create_recurring(
    created_by_name: str,
    paid_by_name: str,
    title: str,
    category: str,
    total_amount: int,
    cron_pattern: str,
    line_items: list[dict] | None = None,
    split_type: str = "equal",
    participant_names: list[str] | None = None,
    discount_amount: int = 0,
) -> dict:
    """Create a recurring expense template that can be executed periodically.

    WORKFLOW: create_recurring → (on schedule) execute_recurring → close_expense
    Templates do NOT affect balances. Only execute_recurring + close_expense does.

    Args:
        created_by_name: Name/ID of the member creating the template.
        paid_by_name: Name/ID of the member who usually pays.
        title: Template title (e.g., 'Weekly Court Booking').
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'.
        total_amount: Amount in VND integer.
        cron_pattern: Recurrence pattern:
            - 'weekly:mon' through 'weekly:sun' — weekly on specific weekday.
            - 'monthly:1' through 'monthly:31' — monthly on specific day.
        line_items: Optional list of line item dicts (same format as
            create_multi_line_expense; quantity may have up to 3 decimals).
            Each item may carry 'participant_slots' — an equal-split share-unit
            map such as {"Alice": 2, "Bob": 1}; each value is 1..1000 and the
            total is at most 1000.
        split_type: Default split strategy — 'equal', 'custom', or 'percentage'.
        participant_names: Default participant names/IDs for each execution.

    Returns:
        Structured dict: {success, message, data: {id, title, category, total_amount,
        paid_by_name, cron_pattern, is_active}}.

    Note: Template is created in 'active' state. Use toggle_recurring to pause.

    Raises:
        ValueError: If creator or payer not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await recurring_tools.create_recurring(
            db,
            tenant_id,
            created_by_name,
            paid_by_name,
            title,
            category,
            total_amount,
            cron_pattern,
            line_items,
            split_type,
            participant_names,
            discount_amount,
            requester_member_id=member_id,
        )


@mcp_tool
async def update_recurring(
    recurring_id: str,
    title: str | None = None,
    category: str | None = None,
    total_amount: int | None = None,
    cron_pattern: str | None = None,
) -> dict:
    """Update a recurring expense template.

    Args:
        recurring_id: The UUID of the recurring template.
        title: New title (optional).
        category: New category (optional).
        total_amount: New amount in VND (optional).
        cron_pattern: New schedule pattern (optional).

    Returns:
        Structured dict: {success, message, data: {id, title, category, total_amount,
        cron_pattern}}. Returns fail envelope if no changes specified.

    Raises:
        ValueError: If recurring template not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await recurring_tools.update_recurring(
            db,
            tenant_id,
            recurring_id,
            title,
            category,
            total_amount,
            cron_pattern,
            requester_member_id=member_id,
        )


@mcp_tool
async def toggle_recurring(recurring_id: str) -> dict:
    """Toggle a recurring expense between active and paused.

    Args:
        recurring_id: The UUID of the recurring template.

    Returns:
        Structured dict: {success, message, data: {id, title, is_active}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await recurring_tools.toggle_recurring(
            db, tenant_id, recurring_id, requester_member_id=member_id
        )


@mcp_tool
async def delete_recurring(recurring_id: str) -> dict:
    """Delete a recurring expense template.

    Args:
        recurring_id: The UUID of the recurring template.

    Returns:
        Structured dict: {success, message, data: {id, title, deleted}}.

    Raises:
        ValueError: If recurring template not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await recurring_tools.delete_recurring(
            db, tenant_id, recurring_id, requester_member_id=member_id
        )


@mcp_tool
async def execute_recurring(recurring_id: str) -> dict:
    """Execute a recurring template to create a new PENDING_APPROVAL expense.

    WORKFLOW: execute_recurring → approve/close_expense (to update balances)
    Creates a pending expense using the template's stored participants, amounts, and splits.
    The expense does NOT affect balances until approved/closed via close_expense.

    Args:
        recurring_id: UUID of the ACTIVE recurring template.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, title, category, total_amount,
        paid_by_name, status, source_recurring_id}}. Use data.cash_out_id for close_expense.

    Raises:
        ValueError: If template not found, paused, or payer no longer exists.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await recurring_tools.execute_recurring(
            db, tenant_id, recurring_id, requester_member_id=member_id
        )
