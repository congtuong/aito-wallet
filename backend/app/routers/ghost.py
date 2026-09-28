import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.schemas.member import MemberResponse
from app.auth.jwt import create_token
from app.shared.dependencies import get_tenant_member, verify_share_token


router = APIRouter(prefix="/api/ghost", tags=["ghost"])


class GhostVerifyRequest(BaseModel):
    member_id: uuid.UUID
    pin: str


class GhostAuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PublicMemberResponse(BaseModel):
    id: uuid.UUID
    name: str
    has_pin: bool


@router.get("/tenants/{tenant_id}/members", response_model=list[PublicMemberResponse])
async def list_tenant_members_public(
    tenant_id: uuid.UUID,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    db: AsyncSession = Depends(get_db),
):
    """List member names for public selection. Requires share_token query param."""
    stmt = select(TenantMember).where(TenantMember.tenant_id == tenant_id)
    result = await db.execute(stmt)
    members = result.scalars().all()

    return [
        PublicMemberResponse(
            id=m.id, name=m.name, has_pin=m.pin is not None and m.pin != ""
        )
        for m in members
    ]


@router.post("/verify", response_model=GhostAuthResponse)
async def verify_ghost_pin(
    data: GhostVerifyRequest,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    db: AsyncSession = Depends(get_db),
):
    """Verify PIN and return a restricted JWT. Requires share_token query param."""
    stmt = select(TenantMember).where(TenantMember.id == data.member_id)
    result = await db.execute(stmt)
    member = result.scalar_one_or_none()

    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    # If PIN is not set, allow setting it but ONLY if phone matches?
    # For now, let's assume the PIN must be set by Admin or first-come-first-served
    # Wait, the plan said: verify phone if PIN is not set.

    # We need a separate endpoint for "Set Initial PIN" with phone verification

    if not member.pin:
        raise HTTPException(
            status_code=400,
            detail="PIN not set. Please use the verification flow to set your PIN.",
        )

    if member.pin != data.pin:
        raise HTTPException(status_code=401, detail="Invalid PIN")

    # Generate restricted JWT using unified token service
    payload = {
        "member_id": str(member.id),
        "tenant_id": str(member.tenant_id),
        "role": "ghost",
    }

    sub = str(member.user_id) if member.user_id else str(member.id)
    token = create_token(user_id=sub, extra_payload=payload)
    return GhostAuthResponse(access_token=token)


class GhostSetPinRequest(BaseModel):
    member_id: uuid.UUID
    phone: str
    pin: str


@router.post("/set-pin")
async def set_initial_pin(
    data: GhostSetPinRequest,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    db: AsyncSession = Depends(get_db),
):
    """Set initial PIN after phone verification. Requires share_token query param."""
    stmt = select(TenantMember).where(TenantMember.id == data.member_id)
    result = await db.execute(stmt)
    member = result.scalar_one_or_none()

    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    if member.pin:
        raise HTTPException(status_code=400, detail="PIN already set")

    if not member.phone or member.phone.strip() != data.phone.strip():
        raise HTTPException(
            status_code=401, detail="Phone number does not match registered member"
        )

    member.pin = data.pin
    await db.commit()
    return {"message": "PIN set successfully"}


@router.get("/tenants/{tenant_id}/me", response_model=MemberResponse)
async def get_ghost_me(
    tenant_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
):
    """Get current ghost member info. Requires JWT + share_token query param."""
    return member
