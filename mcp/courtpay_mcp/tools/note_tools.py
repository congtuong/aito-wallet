"""MCP tools for expense discussions through the backend notes API."""

from uuid import UUID

from courtpay_mcp import backend
from courtpay_mcp.tools._member_resolver import resolve_member_id
from courtpay_mcp.tools._response import ok


def _note_item(note: dict) -> dict:
    return {
        "id": note["id"],
        "author_name": note["author_name"] or "Unknown",
        "content": note["content"],
        "attachment_url": note.get("attachment_url"),
        "created_at": note["created_at"],
    }


async def list_notes(tenant_id: str, cash_out_id: str) -> dict:
    """List an expense's discussion in chronological order."""
    notes = await backend.paginate(
        f"/api/tenants/{tenant_id}/cash-outs/{UUID(cash_out_id)}/notes",
        tenant_id=tenant_id,
    )
    # The API pages newest first; MCP presents the conversation oldest first.
    items = [_note_item(note) for note in reversed(notes)]
    return ok(f"{len(items)} note(s) found", {"notes": items})


async def add_note(
    tenant_id: str,
    cash_out_id: str,
    author_name: str,
    content: str,
    *,
    requester_member_id: str,
) -> dict:
    """Check that the supplied name denotes the authenticated author."""
    author_id = await resolve_member_id(
        tenant_id, author_name, member_id=requester_member_id
    )
    if author_id != requester_member_id:
        raise ValueError("Access denied: you can only add notes as yourself.")

    note = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/cash-outs/{UUID(cash_out_id)}/notes",
        json={"content": content},
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    item = _note_item(note)
    item["cash_out_id"] = note["cash_out_id"]
    return ok(f"Note added by {item['author_name']}.", item)


async def delete_note(
    tenant_id: str, note_id: str, *, requester_member_id: str
) -> dict:
    """Delete a note through the tenant-scoped lookup endpoint."""
    await backend.request(
        "DELETE",
        f"/api/tenants/{tenant_id}/notes/{UUID(note_id)}",
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok("Note deleted.", {"note_id": note_id, "deleted": True})
