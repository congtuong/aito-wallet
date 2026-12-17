import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.shared.roles import is_staff
from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.transfer import (
    DebtSummary,
    TransferCreate,
    TransferResponse,
    TransferUpdate,
)
from courtpay.services.transfers.service import TransferService
from courtpay.shared.dependencies import get_tenant_member, get_admin_member
from courtpay.shared.query import split_statuses
from courtpay.schemas.pagination import PaginationParams, PaginatedResponse

router = APIRouter(prefix="/api/transfers", tags=["transfers"])


@router.get("/{tenant_id}/debt-summary", response_model=DebtSummary)
async def get_debt_summary(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Get aggregated debt summary for a tenant."""
    from courtpay.services.cache.service import RedisCacheService

    service = TransferService(db, cache=RedisCacheService())
    return await service.get_debt_summary(tenant_id, member_id=current_member.id)


@router.get("/{tenant_id}/member-history", response_model=list[TransferResponse])
async def get_member_history(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
    member_id: uuid.UUID | None = None,
    months: Annotated[int, Query(ge=1, le=24)] = 6,
):
    """One member's transfers for the dashboard window, plus anything open.

    Staff may read another member's history; other roles always read their
    own. No pagination — the result is bounded by the month window and the
    member's open debts, not by their whole history.
    """
    target_id = (
        member_id if member_id and is_staff(current_member.role) else current_member.id
    )
    service = TransferService(db)
    rows = await service.list_member_history(tenant_id, target_id, months=months)
    return [TransferResponse.model_validate(t) for t in rows]


@router.get("/{tenant_id}", response_model=PaginatedResponse[TransferResponse])
async def list_transfers(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    params: Annotated[PaginationParams, Depends()],
    db: AsyncSession = Depends(get_db, scope="function"),
    status: str | None = None,
    exclude_status: str | None = None,
    search: str | None = None,
    from_member_id: uuid.UUID | None = None,
    to_member_id: uuid.UUID | None = None,
    cash_out_id: uuid.UUID | None = None,
):
    """List transfers for a tenant, filtered for non-admins."""
    service = TransferService(db)

    # If member is admin/owner, show all. If guest/member, show only their own.
    excluded = split_statuses(exclude_status)
    filters = {
        "status": status,
        "exclude_status": excluded,
        "search": search,
        "from_member_id": from_member_id,
        "to_member_id": to_member_id,
        "cash_out_id": cash_out_id,
    }
    if is_staff(current_member.role):
        items, total = await service.list(
            tenant_id,
            page=params.page,
            page_size=params.page_size,
            **filters,
        )
    else:
        # Filter by member_id (either sender or receiver)
        items, total = await service.list_for_member(
            tenant_id,
            current_member.id,
            page=params.page,
            page_size=params.page_size,
            **filters,
        )

    return PaginatedResponse.create(
        items=[TransferResponse.model_validate(t) for t in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post(
    "/{tenant_id}", response_model=TransferResponse, status_code=status.HTTP_201_CREATED
)
async def create_transfer(
    tenant_id: uuid.UUID,
    data: TransferCreate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Create a pending member-to-member transfer.

    The sender or an admin/owner may record a transfer. The backend owns the
    balance recalculation, activity log and notifications.
    """
    if data.from_member_id != current_member.id and not is_staff(current_member.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: only the sender or admins/owners can create a transfer",
        )

    from courtpay.services.cache.service import RedisCacheService

    service = TransferService(db, cache=RedisCacheService())
    try:
        transfer = await service.create(
            tenant_id=tenant_id,
            cash_out_id=None,
            from_id=data.from_member_id,
            to_id=data.to_member_id,
            amount=data.amount,
            description=data.description,
            created_by=current_member.id,
            status="pending",
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return TransferResponse.model_validate(transfer)


@router.patch("/{tenant_id}/{transfer_id}", response_model=TransferResponse)
async def update_transfer(
    tenant_id: uuid.UUID,
    transfer_id: uuid.UUID,
    data: TransferUpdate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Update a manual transfer's amount, description, or status.

    The sender, the receiver, or an admin/owner may edit. A transfer
    that a bank webhook settled is an immutable source of truth and
    cannot be edited.
    """
    from courtpay.services.cache.service import RedisCacheService

    service = TransferService(db, cache=RedisCacheService())
    try:
        transfer = await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer_id,
            actor_member_id=current_member.id,
            amount=data.amount,
            description=data.description,
            status=data.status,
        )
        return TransferResponse.model_validate(transfer)
    except ValueError as e:
        detail = str(e)
        code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in detail.lower()
            else status.HTTP_403_FORBIDDEN
            if "access denied" in detail.lower()
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=detail)


@router.delete("/{tenant_id}/{transfer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transfer(
    tenant_id: uuid.UUID,
    transfer_id: uuid.UUID,
    admin: Annotated[TenantMember, Depends(get_admin_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Delete a transfer and reverse balance changes."""
    from courtpay.services.cache.service import RedisCacheService

    service = TransferService(db, cache=RedisCacheService())
    try:
        deleted = await service.delete(tenant_id, transfer_id, actor_member_id=admin.id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found"
            )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
