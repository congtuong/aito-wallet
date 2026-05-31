"""MCP tools for cash out notes (discussion)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cash_out_note import CashOutNote
from app.models.tenant_member import TenantMember
from app.repositories.member_repo import MemberRepo
from app.tools._response import ok


async def _resolve_member(repo: MemberRepo, tenant_uuid: uuid.UUID, identifier: str):
    member = await repo.get_by_name(tenant_uuid, identifier)
    if member is not None:
        return member
    try:
        member_uuid = uuid.UUID(identifier)
        member = await repo.get_by_id(member_uuid)
        if member and member.tenant_id == tenant_uuid:
            return member
        return None
    except ValueError:
        return None


async def list_notes(db: AsyncSession, tenant_id: str, cash_out_id: str) -> dict:
    """List notes/comments on an expense."""
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    stmt = (
        select(CashOutNote)
        .where(CashOutNote.cash_out_id == cash_out_uuid)
        .order_by(CashOutNote.created_at.asc())
    )
    result = await db.execute(stmt)
    notes = list(result.scalars().all())

    author_ids = {n.author_member_id for n in notes}
    author_names: dict[uuid.UUID, str] = {}
    if author_ids:
        author_stmt = select(TenantMember).where(TenantMember.id.in_(author_ids))
        author_result = await db.execute(author_stmt)
        author_names = {m.id: m.name for m in author_result.scalars().all()}

    items = [
        {
            "id": str(n.id),
            "author_name": author_names.get(n.author_member_id, "Unknown"),
            "content": n.content,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in notes
    ]

    return ok(
        f"{len(items)} note(s) found",
        {"notes": items},
    )


async def add_note(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    author_name: str,
    content: str,
    requester_member_id: str | None = None,
) -> dict:
    """Add a note/comment to an expense."""
    from app.repositories.cash_out_repo import CashOutRepo

    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    cash_out_repo = CashOutRepo(db)
    cash_out = await cash_out_repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    author = await _resolve_member(member_repo, tenant_uuid, author_name)
    if not author:
        raise ValueError(f"Member '{author_name}' not found.")

    # Verify requester is the author (prevent forging notes under someone else's name)
    if requester_member_id and str(author.id) != requester_member_id:
        raise ValueError("Access denied: you can only add notes as yourself.")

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

    stmt = select(CashOutNote).where(CashOutNote.id == note_uuid)
    result = await db.execute(stmt)
    note = result.scalar_one_or_none()

    if not note:
        raise ValueError("Note not found.")

    # Authorization: only the author or admins/owners can delete the note
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if note.author_member_id != requester_uuid:
            from app.repositories.member_repo import MemberRepo
            member_repo = MemberRepo(db)
            requester_member = await member_repo.get_by_id(requester_uuid)
            tenant_uuid = uuid.UUID(tenant_id)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the author or admins/owners can delete this note.")

    await db.delete(note)
    await db.commit()

    return ok(
        "Note deleted.",
        {"note_id": note_id, "deleted": True},
    )
