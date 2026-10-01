import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.cash_out import (
    CashOutCreate,
    CashOutMemberShareResponse,
    CashOutResponse,
    CashOutTransferOwnership,
    CashOutUpdate,
)
from app.services.cash_outs.service import CashOutService
from app.shared.dependencies import get_tenant_member
from app.models.tenant_member import TenantMember
from app.schemas.pagination import PaginationParams, PaginatedResponse
from app.tasks.queue import ArqQueue
from typing import Annotated

router = APIRouter(prefix="/api/tenants/{tenant_id}/cash-outs", tags=["cash-outs"])


@router.post("", response_model=CashOutResponse, status_code=status.HTTP_201_CREATED)
async def create_cash_out(
    tenant_id: uuid.UUID,
    data: CashOutCreate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db),
):
    """Create a new cash out."""
    service = CashOutService(session, queue=ArqQueue())
    try:
        cash_out = await service.create(
            tenant_id=tenant_id,
            created_by=current_member.id,
            paid_by=data.paid_by,
            title=data.title,
            category=data.category,
            line_items_data=[item.model_dump() for item in data.line_items],
            notes=data.notes,
            discount_amount=data.discount_amount,
        )
        return CashOutResponse.model_validate(cash_out)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("", response_model=PaginatedResponse[CashOutResponse])
async def list_cash_outs(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    params: Annotated[PaginationParams, Depends()],
    status: str | None = None,
    category: str | None = None,
    session: AsyncSession = Depends(get_db),
):
    """List cash outs with optional filters."""
    service = CashOutService(session)
    items, total = await service.list(
        tenant_id=tenant_id,
        status=status,
        category=category,
        page=params.page,
        page_size=params.page_size,
    )
    return PaginatedResponse.create(
        items=[CashOutResponse.model_validate(co) for co in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/{cash_out_id}", response_model=CashOutResponse)
async def get_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db),
):
    """Get a cash out by ID."""
    service = CashOutService(session)
    cash_out = await service.get_with_participants(cash_out_id)
    if not cash_out or str(cash_out.tenant_id) != str(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
        )
    return CashOutResponse.model_validate(cash_out)


@router.patch("/{cash_out_id}", response_model=CashOutResponse)
async def update_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    data: CashOutUpdate,
    session: AsyncSession = Depends(get_db),
):
    """Update a cash out (only if open and member is authorized)."""
    service = CashOutService(session)
    try:
        cash_out = await service.get_with_participants(cash_out_id)
        if not cash_out or str(cash_out.tenant_id) != str(tenant_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
            )

        await service.check_can_edit(cash_out, current_member.id)

        kwargs = data.model_dump(exclude_unset=True)
        if "line_items" in kwargs and kwargs["line_items"] is not None:
            kwargs["line_items_data"] = kwargs.pop("line_items")

        updated = await service.update(cash_out_id, **kwargs)
        return CashOutResponse.model_validate(updated)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST
            if "not found" not in str(e).lower()
            else status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.delete("/{cash_out_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db),
):
    """Delete a cash out (only if open and member is authorized)."""
    service = CashOutService(session)
    try:
        cash_out = await service.get(cash_out_id)
        if not cash_out or str(cash_out.tenant_id) != str(tenant_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
            )

        await service.check_can_edit(cash_out, current_member.id)

        await service.delete(cash_out_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST
            if "not found" not in str(e).lower()
            else status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.post("/{cash_out_id}/close", response_model=CashOutResponse)
async def close_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db),
):
    """Close a cash out and update member balances."""
    service = CashOutService(session, queue=ArqQueue())
    try:
        cash_out = await service.get(cash_out_id)
        if not cash_out or str(cash_out.tenant_id) != str(tenant_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
            )

        await service.check_can_edit(cash_out, current_member.id)

        closed = await service.close(cash_out_id)
        return CashOutResponse.model_validate(closed)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST
            if "not found" not in str(e).lower()
            else status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.post("/{cash_out_id}/cancel", response_model=CashOutResponse)
async def cancel_cash_out(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db),
):
    """Cancel a closed cash out and reverse balance changes."""
    service = CashOutService(session)
    try:
        cash_out = await service.get(cash_out_id)
        if not cash_out or str(cash_out.tenant_id) != str(tenant_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
            )

        await service.check_can_edit(cash_out, current_member.id)

        cancelled = await service.cancel(cash_out_id)
        return CashOutResponse.model_validate(cancelled)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST
            if "not found" not in str(e).lower()
            else status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.patch("/{cash_out_id}/transfer-ownership", response_model=CashOutResponse)
async def transfer_ownership(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    data: CashOutTransferOwnership,
    session: AsyncSession = Depends(get_db),
):
    """Transfer cash out ownership to another member."""
    service = CashOutService(session)
    try:
        cash_out = await service.get(cash_out_id)
        if not cash_out or str(cash_out.tenant_id) != str(tenant_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
            )

        transferred = await service.transfer_ownership(
            cash_out_id, current_member.id, data.new_paid_by
        )
        return CashOutResponse.model_validate(transferred)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST
            if "not found" not in str(e).lower()
            else status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.get(
    "/{cash_out_id}/participants", response_model=list[CashOutMemberShareResponse]
)
async def get_cash_out_participants(
    tenant_id: uuid.UUID,
    cash_out_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    session: AsyncSession = Depends(get_db),
):
    """Get derived member shares for a cash out."""
    service = CashOutService(session)
    cash_out = await service.get_with_participants(cash_out_id)
    if not cash_out or str(cash_out.tenant_id) != str(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Cash out not found"
        )
    return [
        CashOutMemberShareResponse(**share)
        for share in service.get_member_shares(cash_out)
    ]
