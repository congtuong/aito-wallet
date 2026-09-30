import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.ghost_rate_limit import (
    check_change_pin,
    check_set_pin,
    check_verify,
)
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.schemas.member import MemberResponse
from app.auth.jwt import create_token
from app.services.activity_log import write_activity
from app.shared.dependencies import get_tenant_member, verify_share_token


router = APIRouter(prefix="/api/ghost", tags=["ghost"])


def _client_ip(request: Request) -> str:
    """Return the real client IP. Honor X-Forwarded-For (first hop) since
    the app runs behind nginx/Caddy; fall back to the socket peer so direct
    exposure still rate-limits per address.
    """
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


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


class PublicTenantResponse(BaseModel):
    id: uuid.UUID
    name: str


@router.get("/tenants/{tenant_id}", response_model=PublicTenantResponse)
async def get_public_tenant(
    tenant_id: uuid.UUID,
    tenant: Annotated[Tenant, Depends(verify_share_token)],
):
    """Return the tenant's display name for the share-portal brand panel.

    Guarded by the same share_token middleware as `/members` — name is
    not sensitive (it's already echoed in the share link recipients' UI),
    but we still gate it to keep the endpoint consistent with the rest
    of `/api/ghost/*`.
    """
    return PublicTenantResponse(id=tenant.id, name=tenant.name)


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
    request: Request,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    db: AsyncSession = Depends(get_db),
):
    """Verify PIN and return a restricted JWT. Requires share_token query param."""
    if not check_verify(_client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verify attempts. Try again later.",
        )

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
    pin: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


@router.post("/set-pin")
async def set_initial_pin(
    data: GhostSetPinRequest,
    request: Request,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    db: AsyncSession = Depends(get_db),
):
    """Set initial PIN after phone verification. Requires share_token query param."""
    if not check_set_pin(_client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many set-pin attempts. Try again later.",
        )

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


class GhostChangePinRequest(BaseModel):
    old_pin: str
    new_pin: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


@router.post("/change-pin")
async def change_pin(
    data: GhostChangePinRequest,
    tenant_id: Annotated[uuid.UUID, Query(description="Owning tenant UUID")],
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: AsyncSession = Depends(get_db),
):
    """Change a ghost member's PIN. Phase 04 endpoint + Phase 09 audit.

    Requires the ghost JWT (so the active member is known) plus the
    share-token query param. Writes a ``pin.changed`` audit row on
    success.
    """
    if not check_change_pin(str(member.id)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many change-pin attempts. Try again later.",
        )

    tenant = (
        await db.execute(
            select(Tenant).where(
                Tenant.id == tenant_id,
                Tenant.share_token == share_token,
            )
        )
    ).scalar_one_or_none()
    if tenant is None or member.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing share token",
        )

    db_member = await db.get(TenantMember, member.id)
    if db_member is None or db_member.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )

    if not db_member.pin or db_member.pin != data.old_pin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid current PIN",
        )

    db_member.pin = data.new_pin
    await db.flush()
    await write_activity(
        db=db,
        tenant_id=tenant_id,
        actor_id=db_member.id,
        event="pin.changed",
        payload={"member_id": str(db_member.id)},
    )
    return {"message": "PIN changed successfully"}
