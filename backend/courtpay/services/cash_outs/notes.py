import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.shared.roles import is_staff
from courtpay.database import get_db
from courtpay.schemas.cash_out_note import NoteCreate, NoteResponse
from courtpay.services.cash_outs.notes_service import NotesService
from courtpay.services.cash_outs.service import CashOutService
from courtpay.schemas.pagination import PaginatedResponse, PaginationParams

from courtpay.shared.throttles import CREATE_NOTE
from courtpay.shared.dependencies import get_tenant_member
from courtpay.models.tenant_member import TenantMember
from typing import Annotated

router = APIRouter(
    prefix="/api/tenants/{tenant_id}/cash-outs/{cash_out_id}/notes", tags=["notes"]
)


async def _ensure_note_access(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    member: TenantMember,
) -> None:
    """Only participants (or staff) of the expense may see or write its notes.

    The notes route used to be a wider door than the expense itself: any
    member of the tenant who knew an id could read the discussion.
    """
    service = CashOutService(session)
    cash_out = await service.get_with_participants(cash_out_id)
    if (
        cash_out is None
        or cash_out.tenant_id != tenant_id
        or not service.can_view(cash_out, member)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
        )


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
async def add_note(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    data: NoteCreate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Add a note to a cash out."""
    await _ensure_note_access(session, tenant_id, cash_out_id, current_member)
    CREATE_NOTE.enforce(current_member.id)
    service = NotesService(session)
    try:
        note = await service.add_note(
            cash_out_id=cash_out_id,
            author_member_id=current_member.id,
            content=data.content,
            attachment_url=data.attachment_url,
        )
        return NoteResponse.model_validate(note)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("", response_model=PaginatedResponse[NoteResponse])
async def list_notes(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    params: PaginationParams = Depends(),
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """List all notes for a cash out."""
    await _ensure_note_access(session, tenant_id, cash_out_id, current_member)
    service = NotesService(session)
    items, total = await service.list_notes(
        cash_out_id=cash_out_id, page=params.page, page_size=params.page_size
    )
    return PaginatedResponse.create(
        items=[NoteResponse.model_validate(note) for note in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    note_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Delete a note. Only the author or an admin can delete."""
    await _ensure_note_access(session, tenant_id, cash_out_id, current_member)
    service = NotesService(session)
    try:
        await service.delete_note(
            note_id=note_id,
            requester_member_id=current_member.id,
            is_admin=is_staff(current_member.role),
            cash_out_id=cash_out_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
