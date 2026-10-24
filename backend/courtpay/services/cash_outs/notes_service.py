import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut
from courtpay.models.cash_out_note import CashOutNote


class NotesService:
    """Service for managing cash out notes."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def add_note(
        self,
        cash_out_id: uuid.UUID,
        author_member_id: uuid.UUID,
        content: str,
        attachment_url: str | None = None,
    ) -> CashOutNote:
        """Add a note to a cash out."""
        # Verify cash out exists
        stmt = select(CashOut).where(CashOut.id == cash_out_id)
        result = await self.session.execute(stmt)
        cash_out = result.scalar_one_or_none()
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        # Create note
        note = CashOutNote(
            cash_out_id=cash_out_id,
            author_member_id=author_member_id,
            content=content,
            attachment_url=attachment_url,
        )
        self.session.add(note)
        await self.session.flush()
        return note

    async def list_notes(
        self, cash_out_id: uuid.UUID, page: int = 1, page_size: int = 20
    ) -> tuple[list[CashOutNote], int]:
        """List all notes for a cash out, ordered by created_at descending."""
        stmt = select(CashOutNote).where(CashOutNote.cash_out_id == cash_out_id)

        # Get total count
        from sqlalchemy import func

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.session.execute(count_stmt)
        total_count = total.scalar_one()

        stmt = stmt.order_by(CashOutNote.created_at.desc(), CashOutNote.id.desc())
        stmt = stmt.limit(page_size).offset((page - 1) * page_size)
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total_count

    async def delete_note(
        self,
        note_id: uuid.UUID,
        requester_member_id: uuid.UUID,
        is_admin: bool = False,
    ) -> bool:
        """Delete a note. Only the author or an admin can delete."""
        # Get note
        stmt = select(CashOutNote).where(CashOutNote.id == note_id)
        result = await self.session.execute(stmt)
        note = result.scalar_one_or_none()
        if not note:
            raise ValueError("Note not found")

        # Check permissions
        if not is_admin and note.author_member_id != requester_member_id:
            raise PermissionError("Only the note author or admin can delete")

        # Delete note
        await self.session.delete(note)
        await self.session.flush()
        return True
