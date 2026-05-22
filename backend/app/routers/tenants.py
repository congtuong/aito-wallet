import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.tenant import (
    TenantCreate,
    TenantResponse,
    TenantJoin,
    TenantUpdate,
    TenantSetPin,
)
from app.services.tenants.service import TenantService
from app.shared.dependencies import get_current_user, get_admin_member
from app.models import User, TenantMember

router = APIRouter(prefix="/api/tenants", tags=["tenants"])


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    data: TenantCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new tenant. The creator becomes the owner."""
    service = TenantService(db)
    tenant = await service.create(current_user.id, data.name, data.pin)
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        has_pin=tenant.invite_pin is not None,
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
            has_pin=t.invite_pin is not None,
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
        has_pin=tenant.invite_pin is not None,
        created_at=tenant.created_at.isoformat(),
    )


@router.patch("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: uuid.UUID,
    data: TenantUpdate,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a tenant's settings. Only admins/owners can update."""
    if data.name is None or not data.name.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant name is required",
        )

    service = TenantService(db)
    try:
        tenant = await service.update(
            tenant_id, data.name.strip(), requester_member_id=admin_member.id
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        has_pin=tenant.invite_pin is not None,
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
    """Join a tenant using an invite code and optional PIN with 10-attempt rate limiting."""
    from app.services.cache.service import RedisCacheService
    from app.services.tenants.rate_limit import JoinRateLimiter

    cache = RedisCacheService()
    limiter = JoinRateLimiter(cache)

    is_allowed, remaining = await limiter.check_and_increment(current_user.id)
    if not is_allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many join attempts. Please try again in 1 hour.",
        )

    service = TenantService(db)
    try:
        member = await service.join(current_user.id, data.invite_code, data.pin)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    # Success - reset rate limit counter
    await limiter.reset(current_user.id)

    tenant = await service.tenant_repo.get_by_id(member.tenant_id)
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        has_pin=tenant.invite_pin is not None,
        created_at=tenant.created_at.isoformat(),
    )


@router.post("/{tenant_id}/pin", response_model=TenantResponse)
async def set_tenant_pin(
    tenant_id: uuid.UUID,
    data: TenantSetPin,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Set or update the invite PIN for a tenant. Only admins/owners can perform this."""
    service = TenantService(db)
    try:
        tenant = await service.set_pin(
            tenant_id, data.pin, requester_member_id=admin_member.id
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        has_pin=tenant.invite_pin is not None,
        created_at=tenant.created_at.isoformat(),
    )


@router.delete("/{tenant_id}/pin", response_model=TenantResponse)
async def remove_tenant_pin(
    tenant_id: uuid.UUID,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Remove the invite PIN for a tenant. Only admins/owners can perform this."""
    service = TenantService(db)
    try:
        tenant = await service.remove_pin(
            tenant_id, requester_member_id=admin_member.id
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        has_pin=tenant.invite_pin is not None,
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
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete a tenant. Only the owner can delete (enforced in service)."""
    service = TenantService(db)
    try:
        await service.delete(tenant_id, admin_member.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
