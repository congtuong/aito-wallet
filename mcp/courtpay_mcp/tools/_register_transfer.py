"""MCP tools for the transfer domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.transfer_tools``.
"""

from courtpay_mcp.server import current_db
from courtpay_mcp.tools._registration import mcp_tool
from courtpay_mcp.tenant_context import get_member_id, get_tenant_id
from courtpay_mcp.tools import transfer_tools





@mcp_tool
async def create_transfer(
    from_name: str,
    to_name: str,
    amount: int,
    description: str | None = None,
    created_by_name: str | None = None,
) -> dict:
    """Create a money transfer between members (records as completed immediately).

    This directly records a completed money transfer between two members,
    updating their balances immediately.

    Args:
        from_name: Sender's name or UUID.
        to_name: Receiver's name or UUID.
        amount: Transfer amount in VND.
        description: Optional transfer description.
        created_by_name: Optional name or UUID of the member creating the record (defaults to sender).

    Returns:
        Structured response indicating success and transfer details.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await transfer_tools.create_transfer(
            db=db,
            tenant_id=tenant_id,
            from_id=from_name,
            to_id=to_name,
            amount=amount,
            description=description,
            created_by_id=created_by_name,
            requester_member_id=member_id,
        )


@mcp_tool
async def update_transfer(
    transfer_id: str,
    amount: int | None = None,
    description: str | None = None,
    status: str | None = None,
) -> dict:
    """Update a manual transfer's amount, description, or status.

    Args:
        transfer_id: UUID of the transfer to update.
        amount: New amount in VND (optional).
        description: New transfer description (optional).
        status: New status - one of 'pending', 'progressing', 'completed', 'rejected', 'cancelled' (optional).

    Returns:
        Structured response with updated transfer details.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await transfer_tools.update_transfer(
            db=db,
            tenant_id=tenant_id,
            transfer_id=transfer_id,
            amount=amount,
            description=description,
            status=status,
            requester_member_id=member_id,
        )


@mcp_tool
async def list_transfers(
    status: str | None = None,
    from_name: str | None = None,
    to_name: str | None = None,
) -> dict:
    """List financial transfers for the current tenant with optional filters.

    Args:
        status: Filter by status ('pending', 'completed', 'progressing').
        from_name: Filter by sender name/ID.
        to_name: Filter by receiver name/ID.

    Returns:
        Structured response with transfer list.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await transfer_tools.list_transfers(db, tenant_id, status, from_name, to_name)


@mcp_tool
async def delete_transfer(transfer_id: str) -> dict:
    """Delete a transfer and recalculate affected member balances.

    DESTRUCTIVE: Reverses the financial impact. Always confirm with user before calling.
    Use ONLY when the user explicitly asks to reverse a completed transfer.

    Args:
        transfer_id: The UUID of the transfer to delete.

    Returns:
        Structured dict: {success, message, data: {transfer_id, deleted}}.

    Raises:
        ValueError: If transfer not found or access denied.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await transfer_tools.delete_transfer(db, tenant_id, transfer_id, requester_member_id=member_id)


@mcp_tool
async def get_open_transfers_by_status() -> dict:
    """Open transfer amounts per status for the whole tenant.

    Counts and left-over amounts of pending, progressing and partially_paid
    transfers, summed per status. Per-transfer gross: a pair with transfers in
    both directions appears twice here and netted once in get_pairwise_debts().

    Returns:
        Structured dict: {success, message, data: {pending: {count, total},
        progressing: {count, total}, partially_paid: {count, total},
        total_open}}.

    Also see: get_pairwise_debts() for who owes whom (pairwise net).
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await transfer_tools.get_open_transfers_by_status(db, tenant_id)
