"""MCP tools for the note domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.note_tools``.
"""

from courtpay_mcp.server import current_db
from courtpay_mcp.tools._registration import mcp_tool
from courtpay_mcp.tenant_context import get_member_id, get_tenant_id
from courtpay_mcp.tools import note_tools





@mcp_tool
async def list_notes(cash_out_id: str) -> dict:
    """List notes/comments on an expense.

    Args:
        cash_out_id: The UUID of the expense.

    Returns:
        Structured dict: {success, message, data: {notes: [{id, author_name, content,
        created_at}]}}.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await note_tools.list_notes(db, tenant_id, cash_out_id)


@mcp_tool
async def add_note(
    cash_out_id: str,
    author_name: str,
    content: str,
) -> dict:
    """Add a note/comment to an expense for discussion.

    Args:
        cash_out_id: The UUID of the expense.
        author_name: Name/ID of the member adding the note.
        content: The note content.

    Returns:
        Structured dict: {success, message, data: {cash_out_id, author_name}}.

    Raises:
        ValueError: If expense or author not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await note_tools.add_note(db, tenant_id, cash_out_id, author_name, content, requester_member_id=member_id)


@mcp_tool
async def delete_note(note_id: str) -> dict:
    """Delete a note from an expense.

    Args:
        note_id: The UUID of the note to delete.

    Returns:
        Structured dict: {success, message, data: {note_id, deleted}}.

    Raises:
        ValueError: If note not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await note_tools.delete_note(db, tenant_id, note_id, requester_member_id=member_id)
