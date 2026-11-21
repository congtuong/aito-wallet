import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.bank_config import (
    BankConfigCreate,
    BankConfigResponse,
    BankConfigUpdate,
    BankOption,
)
from courtpay.services.bank_configs.service import BankConfigService
from courtpay.services.payments.bankqr import BANK_LIST
from courtpay.shared.dependencies import get_admin_member, get_tenant_member


router = APIRouter(
    prefix="/api/tenants/{tenant_id}/bank-configs", tags=["bank-configs"]
)
bank_list_router = APIRouter(prefix="/api", tags=["bank-list"])


@bank_list_router.get("/bank-list", response_model=list[BankOption])
async def list_banks():
    """Get list of available banks for the dropdown."""
    return BANK_LIST


def _get_service(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> BankConfigService:
    return BankConfigService(db)


@router.get("", response_model=list[BankConfigResponse])
async def list_bank_configs(
    tenant_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: Annotated[BankConfigService, Depends(_get_service)],
):
    """List all bank configs for a tenant (all members can read)."""
    return await service.list_for_tenant(tenant_id)


@router.get("/{bank_config_id}", response_model=BankConfigResponse)
async def get_bank_config(
    tenant_id: uuid.UUID,
    bank_config_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: Annotated[BankConfigService, Depends(_get_service)],
):
    """Get a specific bank config (all members can read)."""
    try:
        return await service.get_for_tenant(tenant_id, bank_config_id)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("", response_model=BankConfigResponse, status_code=status.HTTP_201_CREATED)
async def create_bank_config(
    tenant_id: uuid.UUID,
    data: BankConfigCreate,
    admin: Annotated[TenantMember, Depends(get_admin_member)],
    service: Annotated[BankConfigService, Depends(_get_service)],
):
    """Create a new bank config (admin/owner only)."""
    try:
        return await service.create(
            tenant_id=tenant_id,
            bank_bin=data.bank_bin,
            bank_account_number=data.bank_account_number,
            bank_account_name=data.bank_account_name,
            label=data.label,
            is_default=data.is_default,
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch("/{bank_config_id}", response_model=BankConfigResponse)
async def update_bank_config(
    tenant_id: uuid.UUID,
    bank_config_id: uuid.UUID,
    data: BankConfigUpdate,
    admin: Annotated[TenantMember, Depends(get_admin_member)],
    service: Annotated[BankConfigService, Depends(_get_service)],
):
    """Update a bank config (admin/owner only)."""
    try:
        return await service.update(
            tenant_id=tenant_id,
            bank_config_id=bank_config_id,
            changes=data.model_dump(exclude_unset=True),
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete("/{bank_config_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bank_config(
    tenant_id: uuid.UUID,
    bank_config_id: uuid.UUID,
    admin: Annotated[TenantMember, Depends(get_admin_member)],
    service: Annotated[BankConfigService, Depends(_get_service)],
):
    """Delete a bank config (admin/owner only)."""
    try:
        await service.delete(tenant_id, bank_config_id)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
