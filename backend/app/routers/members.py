import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.member import MemberCreate, MemberResponse, MemberUpdate
from app.services.members.service import MemberService
from app.services.members.balance import remaining_debt, credit as member_credit
from app.shared.dependencies import get_tenant_member, get_admin_member
from app.models.tenant_member import TenantMember
from app.schemas.pagination import PaginationParams, PaginatedResponse

router = APIRouter(prefix="/api/tenants/{tenant_id}/members", tags=["members"])


@router.get("", response_model=PaginatedResponse[MemberResponse])
async def list_members(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    params: Annotated[PaginationParams, Depends()],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all members of a tenant with their balances."""
    service = MemberService(db)
    items, total = await service.list(
        tenant_id, page=params.page, page_size=params.page_size
    )
    responses = []
    for member in items:
        resp = MemberResponse.model_validate(member)
        resp.remaining_debt = await remaining_debt(db, member.id)
        resp.credit = await member_credit(db, member.id)
        responses.append(resp)
    return PaginatedResponse.create(
        items=responses,
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("", response_model=MemberResponse, status_code=status.HTTP_201_CREATED)
async def add_member(
    tenant_id: uuid.UUID,
    data: MemberCreate,
    current_member: Annotated[TenantMember, Depends(get_admin_member)],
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
    return MemberResponse.model_validate(member)


@router.patch("/{member_id}", response_model=MemberResponse)
async def update_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    data: MemberUpdate,
    current_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a member's details."""
    service = MemberService(db)

    # Build update dict from non-None values
    update_data = data.model_dump(exclude_unset=True)

    try:
        member = await service.update(tenant_id, member_id, **update_data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return MemberResponse.model_validate(member)


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Remove a member from a tenant."""
    service = MemberService(db)
    try:
        await service.remove(tenant_id, member_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
