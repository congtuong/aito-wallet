import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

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
from courtpay.schemas.pagination import PaginationParams, PaginatedResponse

router = APIRouter(prefix="/api/transfers", tags=["transfers"])


@router.post("/{tenant_id}", response_model=TransferResponse)
async def create_transfer(
    tenant_id: uuid.UUID,
    data: TransferCreate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
):
    """Record a debt between two members.

    The record is created ``pending``: the receiver confirms it (or refuses
    it) from their side. Creating it ``completed`` would let one member
    fabricate a settled payment between two other people, which is exactly
    the ledger the review flow exists to keep honest.
    """
    # RBAC: Non-admins can only create transfers from themselves
    if (
        current_member.role not in ("admin", "owner")
        and data.from_member_id != current_member.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot create transfers on behalf of other members",
        )

    from courtpay.tasks.queue import ArqQueue
    from courtpay.services.cache.service import RedisCacheService

    service = TransferService(db, queue=ArqQueue(), cache=RedisCacheService())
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
        return transfer
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{tenant_id}/debt-summary", response_model=DebtSummary)
async def get_debt_summary(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
):
    """Get aggregated debt summary for a tenant."""
    from courtpay.services.cache.service import RedisCacheService

    service = TransferService(db, cache=RedisCacheService())
    return await service.get_debt_summary(tenant_id, member_id=current_member.id)


@router.get("/{tenant_id}", response_model=PaginatedResponse[TransferResponse])
async def list_transfers(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    params: Annotated[PaginationParams, Depends()],
    db: AsyncSession = Depends(get_db),
    status: str | None = None,
    search: str | None = None,
):
    """List transfers for a tenant, filtered for non-admins."""
    service = TransferService(db)

    # If member is admin/owner, show all. If guest/member, show only their own.
    if current_member.role in ["admin", "owner"]:
        items, total = await service.list(
            tenant_id,
            page=params.page,
            page_size=params.page_size,
            status=status,
            search=search,
        )
    else:
        # Filter by member_id (either sender or receiver)
        items, total = await service.list_for_member(
            tenant_id,
            current_member.id,
            page=params.page,
            page_size=params.page_size,
            status=status,
            search=search,
        )

    return PaginatedResponse.create(
        items=[TransferResponse.model_validate(t) for t in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.patch("/{tenant_id}/{transfer_id}", response_model=TransferResponse)
async def update_transfer(
    tenant_id: uuid.UUID,
    transfer_id: uuid.UUID,
    data: TransferUpdate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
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
    db: AsyncSession = Depends(get_db),
):
    """Delete a transfer and reverse balance changes."""
    from courtpay.services.cache.service import RedisCacheService

    service = TransferService(db, cache=RedisCacheService())
    try:
        deleted = await service.delete(tenant_id, transfer_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found"
            )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
