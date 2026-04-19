import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.transfer import TransferCreate, TransferResponse
from app.services.transfers.service import TransferService

router = APIRouter(prefix="/transfers", tags=["transfers"])


@router.post("/{tenant_id}", response_model=TransferResponse)
async def create_transfer(
    tenant_id: uuid.UUID,
    data: TransferCreate,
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
    db: AsyncSession = Depends(get_db),
):
    """List all transfers for a tenant."""
    service = TransferService(db)
    return await service.list(tenant_id)


@router.delete("/{tenant_id}/{transfer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transfer(
    tenant_id: uuid.UUID,
    transfer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Delete a transfer and reverse balance changes."""
    service = TransferService(db)
    deleted = await service.delete(transfer_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found"
        )
