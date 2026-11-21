"""Admin-only endpoints for archived member list + restore.

Provides:
- GET  /api/tenants/{tenant_id}/members/archived  (admin)
- POST /api/tenants/{tenant_id}/members/{member_id}/restore  (admin)
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.schemas.member import MemberResponse
from courtpay.schemas.pagination import PaginationParams, PaginatedResponse
from courtpay.services.members.balance import credit as member_credit
from courtpay.services.members.balance import incoming_credit, remaining_debt
from courtpay.services.members.service import MemberService
from courtpay.shared.dependencies import get_admin_member
from courtpay.models.tenant_member import TenantMember


router = APIRouter(
    prefix="/api/tenants/{tenant_id}/members",
    tags=["members"],
)


@router.get("/archived", response_model=PaginatedResponse[MemberResponse])
async def list_archived_members(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_admin_member)],
    params: Annotated[PaginationParams, Depends()],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """List archived members of a tenant (admin only)."""
    service = MemberService(db)
    items, total = await service.list_archived(
        tenant_id, page=params.page, page_size=params.page_size
    )
    responses = []
    for member in items:
        resp = MemberResponse.model_validate(member)
        resp.remaining_debt = await remaining_debt(db, member.id)
        resp.credit = await member_credit(db, member.id)
        resp.incoming_credit = await incoming_credit(db, member.id)
        # member_credit() recalculates and writes the canonical signed balance;
        # the response snapshot was taken before that recalculation.
        resp.balance = member.balance
        responses.append(resp)
    return PaginatedResponse.create(
        items=responses,
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("/{member_id}/restore", response_model=MemberResponse)
async def restore_member(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Restore an archived member (admin only)."""
    service = MemberService(db)
    try:
        member = await service.restore(
            tenant_id,
            member_id,
            actor_id=current_member.id,
            actor_role=current_member.role,
        )
    except ValueError as exc:
        detail = str(exc)
        lowered = detail.lower()
        code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in lowered
            else status.HTTP_403_FORBIDDEN
            if "only an owner" in lowered
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=detail)

    resp = MemberResponse.model_validate(member)
    resp.remaining_debt = await remaining_debt(db, member.id)
    resp.credit = await member_credit(db, member.id)
    resp.incoming_credit = await incoming_credit(db, member.id)
    resp.balance = member.balance
    return resp
