import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated

from app.database import get_db
from app.models.bank_config import BankConfig
from app.models.tenant_member import TenantMember
from app.schemas.bank_config import (
    BankConfigCreate,
    BankConfigUpdate,
    BankConfigResponse,
    BankOption,
)
from app.services.payments.bankqr import BANK_LIST
from app.shared.dependencies import get_tenant_member

router = APIRouter(
    prefix="/api/tenants/{tenant_id}/bank-configs", tags=["bank-configs"]
)
bank_list_router = APIRouter(prefix="/api", tags=["bank-list"])


@bank_list_router.get("/bank-list", response_model=list[BankOption])
async def list_banks():
    """Get list of available banks for the dropdown."""
    return BANK_LIST


@router.get("/", response_model=list[BankConfigResponse])
async def list_bank_configs(
    tenant_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all bank configs for a tenant (all members can read)."""
    stmt = select(BankConfig).where(BankConfig.tenant_id == tenant_id)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{bank_config_id}", response_model=BankConfigResponse)
async def get_bank_config(
    tenant_id: uuid.UUID,
    bank_config_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get a specific bank config (all members can read)."""
    stmt = select(BankConfig).where(
        BankConfig.id == bank_config_id,
        BankConfig.tenant_id == tenant_id,
    )
    result = await db.execute(stmt)
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Bank config not found"
        )
    return config


async def _get_bank_info(bin_code: str) -> tuple[str, str] | None:
    """Get bank name and short name from bin code."""
    for bank in BANK_LIST:
        if bank["bin"] == bin_code:
            return bank["name"], bank["shortName"]
    return None


async def _ensure_single_default(
    tenant_id: uuid.UUID, db: AsyncSession, exclude_id: uuid.UUID | None = None
) -> None:
    """Unset any existing default bank config for the tenant (except exclude_id)."""
    stmt = select(BankConfig).where(
        BankConfig.tenant_id == tenant_id,
        BankConfig.is_default.is_(True),
    )
    if exclude_id:
        stmt = stmt.where(BankConfig.id != exclude_id)
    result = await db.execute(stmt)
    defaults = result.scalars().all()
    for default in defaults:
        default.is_default = False


@router.post("", response_model=BankConfigResponse, status_code=status.HTTP_201_CREATED)
async def create_bank_config(
    tenant_id: uuid.UUID,
    data: BankConfigCreate,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new bank config (admin/owner only)."""
    if member.role not in {"owner", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required"
        )

    bank_info = await _get_bank_info(data.bank_bin)
    if not bank_info:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid bank bin code"
        )
    bank_name, bank_short_name = bank_info

    if data.is_default:
        await _ensure_single_default(tenant_id, db)

    config = BankConfig(
        tenant_id=tenant_id,
        bank_bin=data.bank_bin,
        bank_name=bank_name,
        bank_short_name=bank_short_name,
        bank_account_number=data.bank_account_number,
        bank_account_name=data.bank_account_name,
        label=data.label,
        is_default=data.is_default,
    )
    db.add(config)
    await db.commit()
    await db.refresh(config)
    return config


@router.patch("/{bank_config_id}", response_model=BankConfigResponse)
async def update_bank_config(
    tenant_id: uuid.UUID,
    bank_config_id: uuid.UUID,
    data: BankConfigUpdate,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a bank config (admin/owner only)."""
    if member.role not in {"owner", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required"
        )

    stmt = select(BankConfig).where(
        BankConfig.id == bank_config_id,
        BankConfig.tenant_id == tenant_id,
    )
    result = await db.execute(stmt)
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Bank config not found"
        )

    update_data = data.model_dump(exclude_unset=True)

    if "bank_bin" in update_data:
        bank_info = await _get_bank_info(update_data["bank_bin"])
        if not bank_info:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid bank bin code"
            )
        config.bank_name, config.bank_short_name = bank_info

    if data.is_default:
        await _ensure_single_default(tenant_id, db, exclude_id=bank_config_id)

    for field, value in update_data.items():
        if field == "bank_bin":
            config.bank_bin = value
        elif field not in ("is_default",):
            setattr(config, field, value)

    if data.is_default is not None:
        config.is_default = data.is_default

    await db.commit()
    await db.refresh(config)
    return config


@router.delete("/{bank_config_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bank_config(
    tenant_id: uuid.UUID,
    bank_config_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete a bank config (admin/owner only)."""
    if member.role not in {"owner", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required"
        )

    stmt = select(BankConfig).where(
        BankConfig.id == bank_config_id,
        BankConfig.tenant_id == tenant_id,
    )
    result = await db.execute(stmt)
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Bank config not found"
        )

    await db.delete(config)
    await db.commit()
