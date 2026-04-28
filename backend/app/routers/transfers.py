import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.tenant_member import TenantMember
from app.schemas.transfer import TransferCreate, TransferResponse
from app.services.transfers.service import TransferService
from app.shared.dependencies import get_tenant_member, get_admin_member

router = APIRouter(prefix="/transfers", tags=["transfers"])


@router.post("/{tenant_id}", response_model=TransferResponse)
async def create_transfer(
    tenant_id: uuid.UUID,
    data: TransferCreate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
):
    """Create a new transfer between members."""
    service = TransferService(db)
    try:
        transfer = await service.create(
            tenant_id=tenant_id,
            cash_out_id=None,
            from_id=data.from_member_id,
            to_id=data.to_member_id,
            amount=data.amount,
            description=data.description,
            created_by=data.from_member_id,  # Sender creates the transfer
        )
        return transfer
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{tenant_id}", response_model=list[TransferResponse])
async def list_transfers(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
):
    """List transfers for a tenant, filtered for non-admins."""
    service = TransferService(db)

    # If member is admin/owner, show all. If guest/member/ghost, show only their own.
    if current_member.role in ["admin", "owner"]:
        return await service.list(tenant_id)

    # Filter by member_id (either sender or receiver)
    return await service.list_for_member(tenant_id, current_member.id)


@router.delete("/{tenant_id}/{transfer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transfer(
    tenant_id: uuid.UUID,
    transfer_id: uuid.UUID,
    admin: Annotated[TenantMember, Depends(get_admin_member)],
    db: AsyncSession = Depends(get_db),
):
    """Delete a transfer and reverse balance changes."""
    service = TransferService(db)
    deleted = await service.delete(transfer_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found"
        )
