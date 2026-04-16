import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.tenant import TenantCreate, TenantResponse, TenantJoin, TenantUpdate
from app.services.tenants.service import TenantService
from app.shared.dependencies import get_current_user
from app.models.user import User

router = APIRouter(prefix="/api/tenants", tags=["tenants"])


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    data: TenantCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new tenant. The creator becomes the owner."""
    service = TenantService(db)
    tenant = await service.create(current_user.id, data.name)
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        created_at=tenant.created_at.isoformat(),
    )


@router.get("", response_model=list[TenantResponse])
async def list_my_tenants(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all tenants the current user is a member of."""
    service = TenantService(db)
    tenants = await service.list_for_user(current_user.id)
    return [
        TenantResponse(
            id=t.id,
            name=t.name,
            invite_code=t.invite_code,
            created_at=t.created_at.isoformat(),
        )
        for t in tenants
    ]


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get a single tenant by ID."""
    service = TenantService(db)
    tenant = await service.tenant_repo.get_by_id(tenant_id)
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        created_at=tenant.created_at.isoformat(),
    )


@router.patch("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: uuid.UUID,
    data: TenantUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a tenant that the current user belongs to."""
    from app.shared.repository import SQLAlchemyRepository
    from app.models.tenant_member import TenantMember

    member_repo = SQLAlchemyRepository(TenantMember, db)
    members = await member_repo.get_all(tenant_id=tenant_id, user_id=current_user.id)
    if not members:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this tenant",
        )
    if data.name is None or not data.name.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant name is required",
        )

    service = TenantService(db)
    try:
        tenant = await service.update(tenant_id, data.name.strip())
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        created_at=tenant.created_at.isoformat(),
    )


@router.post(
    "/join", response_model=TenantResponse, status_code=status.HTTP_201_CREATED
)
async def join_tenant(
    data: TenantJoin,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Join a tenant using an invite code."""
    service = TenantService(db)
    member = await service.join(current_user.id, data.invite_code)
    tenant = await service.tenant_repo.get_by_id(member.tenant_id)
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        created_at=tenant.created_at.isoformat(),
    )


@router.delete("/{tenant_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
async def leave_tenant(
    tenant_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Leave a tenant."""
    from app.shared.repository import SQLAlchemyRepository
    from app.models.tenant_member import TenantMember

    member_repo = SQLAlchemyRepository(TenantMember, db)
    members = await member_repo.get_all(tenant_id=tenant_id, user_id=current_user.id)
    if not members:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not a member of this tenant",
        )

    service = TenantService(db)
    await service.leave(members[0].id, tenant_id)


@router.delete("/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tenant(
    tenant_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete a tenant. Only the owner can delete."""
    from app.shared.repository import SQLAlchemyRepository
    from app.models.tenant_member import TenantMember

    member_repo = SQLAlchemyRepository(TenantMember, db)
    members = await member_repo.get_all(tenant_id=tenant_id, user_id=current_user.id)
    if not members:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this tenant",
        )

    service = TenantService(db)
    await service.delete(tenant_id, members[0].id)
