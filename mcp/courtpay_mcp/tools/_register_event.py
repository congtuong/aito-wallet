"""MCP tools for the event domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.event_tools``.
"""

from courtpay_mcp.server import current_db
from courtpay_mcp.tools._registration import mcp_tool
from courtpay_mcp.tenant_context import get_member_id, get_tenant_id
from courtpay_mcp.tools import event_tools





@mcp_tool
async def create_event(
    title: str,
    description: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    location: str | None = None,
) -> dict:
    """Create a new RSVP/plan event for the group.

    WORKFLOW: create_event → event_vote (per participant) → event_close_voting → event_convert.

    Args:
        title: Short event title (1-200 chars).
        description: Optional details (court, equipment, time).
        start_time: Optional ISO-8601 start datetime (e.g., '2026-10-04T10:00:00Z').
        end_time: Optional ISO-8601 end datetime (must be on or after start_time).
        location: Optional venue name.

    Returns:
        Structured dict: {success, message, data: {event_id, title, status, created_by_name}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await event_tools.create_event(
            db, tenant_id, title, description, start_time, end_time, location,
            requester_member_id=member_id,
        )


@mcp_tool
async def list_events(status_filter: str | None = None) -> dict:
    """List events for the current tenant.

    Args:
        status_filter: One of 'open', 'voting_closed', 'converted', 'cancelled'. Omit for all.

    Returns:
        Structured dict: {success, message, data: {events: [{id, title, status,
        vote_count, created_by_name, start_time, end_time, location}]}}.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await event_tools.list_events(db, tenant_id, status_filter)


@mcp_tool
async def event_vote(event_id: str) -> dict:
    """Cast the current member's RSVP vote on an open event. Idempotent — repeating is safe.

    Args:
        event_id: UUID of the target event.

    Returns:
        Structured dict: {success, message, data: {vote_id, event_id, vote_kind}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await event_tools.event_vote(db, tenant_id, event_id, requester_member_id=member_id)


@mcp_tool
async def event_close_voting(event_id: str) -> dict:
    """Close voting on an open event (host or admin only). Required before event_convert.

    Args:
        event_id: UUID of the event.

    Returns:
        Structured dict: {success, message, data: {event_id, status}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await event_tools.event_close_voting(
            db, tenant_id, event_id, requester_member_id=member_id,
        )


@mcp_tool
async def event_convert(
    event_id: str,
    paid_by_member_id: str,
    category: str,
    total_amount: int,
    split_type: str,
    title: str | None = None,
    line_item_description: str | None = None,
    custom_amounts: dict[str, int] | None = None,
    percentages: dict[str, int] | None = None,
    notes: str | None = None,
) -> dict:
    """Convert a voting-closed event into a shared expense (CashOut).

    WORKFLOW: event_close_voting → event_convert → approve_expense (participants) → close_expense (to update balances).
    Voters become the default participant pool.

    Args:
        event_id: UUID of the (closed) event.
        paid_by_member_id: Name or UUID of the member who actually paid.
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'.
        total_amount: Total amount in VND integer (must be > 0).
        split_type: 'equal', 'custom', 'percentage', or 'host_pays_all'.
        title: Optional expense title (defaults to event title).
        line_item_description: Optional line item description.
        custom_amounts: For 'custom', {member_id: vnd_amount}. Must sum to total_amount.
        percentages: For 'percentage', {member_id: percent}. Must sum to 100.
        notes: Optional notes.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, event_id, title, category,
        total_amount, status, voter_count}}.
        The event is now 'converted' and points at its expense. Next:
        approve_expense(cash_out_id) from a majority of participants, then
        close_expense(cash_out_id) to update balances.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await event_tools.event_convert(
            db, tenant_id, event_id, paid_by_member_id, category,
            total_amount, split_type, title, line_item_description,
            custom_amounts, percentages, notes,
            requester_member_id=member_id,
        )


@mcp_tool
async def get_or_create_share_token(rotate: bool = False) -> dict:
    """Get the tenant's iCal share token (auto-mints if missing). Admin only.

    The token gates a public, read-only RFC-5545 feed so members can subscribe
    to the group calendar from Google / Apple / Outlook without an account.

    Args:
        rotate: If true, mint a new token (invalidates the old URL).

    Returns:
        Structured dict: {success, message, data: {share_token, rotated}}.

    Raises:
        ValueError: If requester is missing or not an admin/owner.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await event_tools.get_or_create_share_token(
            db, tenant_id, rotate, requester_member_id=member_id,
        )
