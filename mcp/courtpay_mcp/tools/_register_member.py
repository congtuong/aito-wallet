"""MCP tools for the member domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.member_tools``.
"""

from courtpay_mcp.server import current_db, mcp
from courtpay_mcp.tenant_context import get_member_id, get_tenant_id
from courtpay_mcp.tools import member_tools





@mcp.tool()
async def list_members(search: str | None = None) -> dict:
    """List all members with their current balances.

    Retrieves a list of all members associated with the current tenant,
    showing their unique ID, name, and current financial balance.

    Args:
        search: Optional name filter (case-insensitive partial match).

    Returns:
        Structured response with member list.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await member_tools.list_members(db, tenant_id, search)


@mcp.tool()
async def get_balance(name: str) -> dict:
    """Get the current balance for a specific member by name or ID.

    Args:
        name: The member's name or their UUID string.

    Returns:
        Structured dict: {success, message, data: {id, name, balance}}.
        Positive balance = owed money; negative = owes money.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await member_tools.get_balance(db, tenant_id, name)


@mcp.tool()
async def add_member(
    name: str,
    phone: str | None = None,
    email: str | None = None,
) -> dict:
    """Add a new member to the group.

    One of ``phone`` or ``email`` is required. Both are tried when a real
    account later joins, so either one links the account to this row.

    Args:
        name: The display name of the new member.
        phone: The phone number of the member (optional).
        email: The email address of the member (optional).

    Returns:
        Structured dict: {success, message, data: {id, name, balance, role}}.
        Returns fail envelope if name already exists.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await member_tools.add_member(
            db, tenant_id, name, phone, email, requester_member_id=member_id
        )


@mcp.tool()
async def update_member(
    member_identifier: str,
    name: str | None = None,
    role: str | None = None,
    phone: str | None = None,
) -> dict:
    """Update a member's name, role, or phone.

    Args:
        member_identifier: The member's current name or UUID.
        name: New display name (optional). Must be unique within the group.
        role: New role — one of 'owner', 'admin', 'member', 'guest' (optional).
        phone: New phone number (optional).

    Returns:
        Structured dict: {success, message, data: {id, name, role}}.
        Returns fail envelope if no changes specified.

    Raises:
        ValueError: If new name conflicts with existing member or member not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await member_tools.update_member(db, tenant_id, member_identifier, name, role, phone, requester_member_id=member_id)


@mcp.tool()
async def remove_member(member_identifier: str) -> dict:
    """Remove a member from the group.

    DESTRUCTIVE: Always confirm with user before calling.
    Restrictions:
    - Cannot remove the owner (must transfer ownership first).
    - Cannot remove members with pending settlement transfers.

    Args:
        member_identifier: The member's name or UUID.

    Returns:
        Structured dict: {success, message, data: {id, name, removed}}.

    Raises:
        ValueError: If member is the owner or has pending transfers.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await member_tools.remove_member(db, tenant_id, member_identifier, requester_member_id=member_id)
