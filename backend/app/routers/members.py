import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.member import MemberCreate, MemberResponse, MemberUpdate
from app.services.activity_log import write_activity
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
    q: Annotated[str | None, Query(description="Fuzzy match on name or phone")] = None,
    role: Annotated[str | None, Query(description="Exact match on member role")] = None,
    is_ghost: Annotated[
        bool | None, Query(description="Filter to ghost (true) or linked (false)")
    ] = None,
    archived: Annotated[
        bool | None,
        Query(description="Include archived members. Default false (active only)."),
    ] = None,
):
    """List members of a tenant with their balances.

    Supports fuzzy search on name/phone, plus role / ghost / archived
    filters. Archived members are excluded by default.
    """
    service = MemberService(db)
    items, total = await service.list(
        tenant_id,
        page=params.page,
        page_size=params.page_size,
        q=q,
        role=role,
        is_ghost=is_ghost,
        archived=archived,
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


@router.get("/{member_id}", response_model=MemberResponse)
async def get_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Fetch a single member by id. Self or admin only — non-admin members
    can only fetch their own row."""
    member = await db.get(TenantMember, member_id)
    if member is None or member.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    if current_member.id != member.id and current_member.role not in (
        "admin",
        "owner",
        "tenant_admin",
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or self required to view a member",
        )

    resp = MemberResponse.model_validate(member)
    resp.remaining_debt = await remaining_debt(db, member.id)
    resp.credit = await member_credit(db, member.id)
    return resp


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
    """Remove a member from a tenant (soft-delete / archive)."""
    service = MemberService(db)
    try:
        await service.remove(
            tenant_id,
            member_id,
            actor_id=current_member.id,
            reason="user_requested",
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


# ---------- Phase 09: admin member pin reset -------------------------------


class MemberPinResetRequest(BaseModel):
    pin: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


@router.post(
    "/{member_id}/pin/reset",
    status_code=status.HTTP_200_OK,
)
async def reset_member_pin(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    data: MemberPinResetRequest,
    current_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Admin reset of a member's ghost-portal PIN. Writes ``pin.reset`` audit."""
    member = await db.get(TenantMember, member_id)
    if member is None or member.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )

    member.pin = data.pin
    await db.flush()
    await write_activity(
        db=db,
        tenant_id=tenant_id,
        actor_id=current_member.id,
        event="pin.reset",
        payload={"member_id": str(member.id)},
    )
    return {"message": "PIN reset"}
