import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.member import MemberCreate, MemberResponse, MemberUpdate
from app.services.members.service import MemberService
from app.shared.dependencies import get_tenant_member
from app.models.tenant_member import TenantMember

router = APIRouter(prefix="/api/tenants/{tenant_id}/members", tags=["members"])


@router.get("", response_model=list[MemberResponse])
async def list_members(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all members of a tenant with their balances."""
    service = MemberService(db)
    members = await service.list(tenant_id)
    return [
        MemberResponse(
            id=m.id,
            tenant_id=m.tenant_id,
            user_id=m.user_id,
            name=m.name,
            phone=m.phone,
            balance=m.balance,
            role=m.role,
            joined_at=m.joined_at.isoformat()
            if hasattr(m.joined_at, "isoformat")
            else str(m.joined_at),
        )
        for m in members
    ]


@router.post("", response_model=MemberResponse, status_code=status.HTTP_201_CREATED)
async def add_member(
    tenant_id: uuid.UUID,
    data: MemberCreate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Add a new member to a tenant. Creates a ghost member if no user exists."""
    service = MemberService(db)
    member = await service.add(
        tenant_id=tenant_id,
        name=data.name,
        phone=data.phone,
        role=data.role,
    )
    return MemberResponse(
        id=member.id,
        tenant_id=member.tenant_id,
        user_id=member.user_id,
        name=member.name,
        phone=member.phone,
        balance=member.balance,
        role=member.role,
        joined_at=member.joined_at.isoformat()
        if hasattr(member.joined_at, "isoformat")
        else str(member.joined_at),
    )


@router.patch("/{member_id}", response_model=MemberResponse)
async def update_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    data: MemberUpdate,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a member's details."""
    service = MemberService(db)

    # Build update dict from non-None values
    update_data = {}
    if data.name is not None:
        update_data["name"] = data.name
    if data.phone is not None:
        update_data["phone"] = data.phone
    if data.role is not None:
        update_data["role"] = data.role

    try:
        member = await service.update(tenant_id, member_id, **update_data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return MemberResponse(
        id=member.id,
        tenant_id=member.tenant_id,
        user_id=member.user_id,
        name=member.name,
        phone=member.phone,
        balance=member.balance,
        role=member.role,
        joined_at=member.joined_at.isoformat()
        if hasattr(member.joined_at, "isoformat")
        else str(member.joined_at),
    )


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Remove a member from a tenant."""
    service = MemberService(db)
    try:
        await service.remove(tenant_id, member_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
