import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.member import MemberResponse, MemberUpdate, ResetPinResponse
from app.services.auth.pin_reset import (
    MemberNotFoundError,
    PinResetService,
)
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
    archived: Annotated[
        bool | None,
        Query(description="Include archived members. Default false (active only)."),
    ] = None,
):
    """List members of a tenant with their balances.

    Supports fuzzy search on name/phone, plus role and archived filters.
    Archived members are excluded by default.
    """
    service = MemberService(db)
    items, total = await service.list(
        tenant_id,
        page=params.page,
        page_size=params.page_size,
        q=q,
        role=role,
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


@router.patch("/{member_id}", response_model=MemberResponse)
async def update_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    data: MemberUpdate,
    current_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a member's details. Use ``PUT /api/tenants/{id}/pin`` for
    the tenant-level invite PIN instead.
    """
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


@router.post(
    "/{member_id}/reset-pin",
    response_model=ResetPinResponse,
)
async def reset_member_pin(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate a fresh PIN for *member_id*. Admin-only.

    The plaintext PIN is returned in the response body so the admin can
    share it out-of-band. ``auth_version`` is bumped so any outstanding
    ghost JWT for the member is rejected on the next request.
    """
    service = PinResetService(db)
    try:
        new_pin = await service.reset(
            tenant_id=tenant_id,
            member_id=member_id,
            # ``actor_member_id`` is the activity-log FK target — must be
            # a tenant_members.id. ``actor_user_id`` records who triggered
            # it (nullable; ghost admins have no linked User).
            actor_member_id=admin_member.id,
            actor_user_id=admin_member.user_id,
        )
    except MemberNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    return ResetPinResponse(member_id=member_id, pin=new_pin)
