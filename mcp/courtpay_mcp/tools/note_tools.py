"""MCP tools for cash out notes (discussion)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.models.cash_out_note import CashOutNote
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._member_resolver import _resolve_member
from courtpay_mcp.tools._response import ok


async def list_notes(db: AsyncSession, tenant_id: str, cash_out_id: str) -> dict:
    """List notes/comments on an expense."""
    cash_out_uuid = uuid.UUID(cash_out_id)

    # The expense must belong to the caller's tenant: notes are keyed by
    # cash_out_id alone, so an unscoped lookup would leak another tenant's
    # discussion.
    await _resolve_cash_out(CashOutRepo(db), cash_out_uuid, uuid.UUID(tenant_id))

    stmt = (
        select(CashOutNote)
        .where(CashOutNote.cash_out_id == cash_out_uuid)
        .order_by(CashOutNote.created_at.asc())
    )
    result = await db.execute(stmt)
    notes = list(result.scalars().all())

    author_names = await _load_note_author_names(db, notes)

    items = _build_note_items(notes, author_names)

    return ok(
        f"{len(items)} note(s) found",
        {"notes": items},
    )


async def _load_note_author_names(
    db: AsyncSession,
    notes: list[CashOutNote],
) -> dict[uuid.UUID, str]:
    """Load the display names of every note author."""
    author_ids = {n.author_member_id for n in notes}
    author_names: dict[uuid.UUID, str] = {}
    if author_ids:
        author_stmt = select(TenantMember).where(TenantMember.id.in_(author_ids))
        author_result = await db.execute(author_stmt)
        author_names = {m.id: m.name for m in author_result.scalars().all()}
    return author_names


def _build_note_items(
    notes: list[CashOutNote],
    author_names: dict[uuid.UUID, str],
) -> list[dict]:
    """Build the note payload of a list response."""
    return [
        {
            "id": str(n.id),
            "author_name": author_names.get(n.author_member_id, "Unknown"),
            "content": n.content,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in notes
    ]


async def add_note(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    author_name: str,
    content: str,
    requester_member_id: str | None = None,
) -> dict:
    """Add a note/comment to an expense."""
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    cash_out_repo = CashOutRepo(db)
    cash_out = await _resolve_cash_out(cash_out_repo, cash_out_uuid, tenant_uuid)
    author = await _resolve_note_author(member_repo, tenant_uuid, author_name)

    # Verify requester is the author (prevent forging notes under someone else's name)
    _ensure_note_author(requester_member_id, author)

    note = CashOutNote(
        cash_out_id=cash_out_uuid,
        author_member_id=author.id,
        content=content,
    )
    db.add(note)
    await db.commit()

    return ok(
        f"Note added by {author.name} on '{cash_out.title}'.",
        {"cash_out_id": cash_out_id, "author_name": author.name},
    )


async def delete_note(
    db: AsyncSession,
    tenant_id: str,
    note_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Delete a note from an expense. Only the note author can delete."""
    note_uuid = uuid.UUID(note_id)

    note = await _fetch_note_or_raise(db, note_uuid)
    # Authorize against the note's own expense, not the caller's tenant:
    # a note id alone must not grant access to another tenant's expense.
    await _ensure_note_in_tenant(db, note, uuid.UUID(tenant_id))

    # Authorization: only the author or admins/owners can delete the note
    await _authorize_note_deletion(db, note, requester_member_id, tenant_id)

    await db.delete(note)
    await db.commit()

    return ok(
        "Note deleted.",
        {"note_id": note_id, "deleted": True},
    )


# --- Helpers ---

async def _resolve_cash_out(cash_out_repo, cash_out_uuid: uuid.UUID, tenant_uuid: uuid.UUID):
    """Fetch the expense and ensure it belongs to the tenant."""
    cash_out = await cash_out_repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")
    return cash_out


async def _resolve_note_author(member_repo: MemberRepo, tenant_uuid: uuid.UUID, author_name: str):
    """Resolve the note author by name."""
    author = await _resolve_member(member_repo, tenant_uuid, author_name)
    if not author:
        raise ValueError(f"Member '{author_name}' not found.")
    return author


def _ensure_note_author(requester_member_id: str | None, author) -> None:
    """Verify the requester is the author (prevent forging notes under someone else's name)."""
    if requester_member_id and str(author.id) != requester_member_id:
        raise ValueError("Access denied: you can only add notes as yourself.")


async def _fetch_note_or_raise(db: AsyncSession, note_uuid: uuid.UUID):
    """Fetch a note by id, raising when it does not exist."""
    stmt = select(CashOutNote).where(CashOutNote.id == note_uuid)
    result = await db.execute(stmt)
    note = result.scalar_one_or_none()

    if not note:
        raise ValueError("Note not found.")
    return note


async def _ensure_note_in_tenant(
    db: AsyncSession,
    note: CashOutNote,
    tenant_uuid: uuid.UUID,
) -> None:
    """Reject a note whose expense belongs to another tenant as not found."""
    cash_out = await CashOutRepo(db).get_by_id(note.cash_out_id)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Note not found.")


async def _authorize_note_deletion(
    db: AsyncSession,
    note,
    requester_member_id: str | None,
    tenant_id: str,
) -> None:
    """Only the note author or admins/owners may delete the note."""
    if not requester_member_id:
        return
    requester_uuid = uuid.UUID(requester_member_id)
    if note.author_member_id == requester_uuid:
        return
    await _require_note_delete_privilege(db, requester_uuid, tenant_id)


async def _require_note_delete_privilege(
    db: AsyncSession,
    requester_uuid: uuid.UUID,
    tenant_id: str,
) -> None:
    """Raise unless the requester is an admin/owner of the tenant."""
    member_repo = MemberRepo(db)
    requester_member = await member_repo.get_by_id(requester_uuid)
    tenant_uuid = uuid.UUID(tenant_id)
    if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
        raise ValueError("Access denied: only the author or admins/owners can delete this note.")
