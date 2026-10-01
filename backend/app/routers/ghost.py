import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_token
from app.database import get_db
from app.middleware.ghost_rate_limit import (
    check_change_pin,
    check_set_pin,
    check_verify,
    status_for,
)
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.schemas.member import MemberResponse
from app.services.activity_log import write_activity
from app.services.ghost.service import (
    GhostAuthError,
    GhostNotFoundError,
    GhostService,
    GhostStateError,
)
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
    invite_code: str


def _get_service(db: Annotated[AsyncSession, Depends(get_db)]) -> GhostService:
    return GhostService(db)


@router.get("/rate-limit-status")
async def get_rate_limit_status(
    request: Request,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
):
    """Report remaining quota per action. Requires share_token only;
    change-pin bucket defaults to the client IP when unauthenticated.
    """
    return status_for(_client_ip(request), None)


class GhostPreviewLinkRequest(BaseModel):
    phone: str


@router.post("/preview-link")
async def preview_link(
    data: GhostPreviewLinkRequest,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    service: GhostService = Depends(_get_service),
):
    """Return ghost members across tenants matching the supplied phone. Used
    by the share-portal link-back flow so a member sees the ghost pages they
    could claim once they sign up.
    """
    matches = await service.find_ghost_matches(data.phone)
    return {"matches": matches}


@router.get("/tenants/{tenant_id}", response_model=PublicTenantResponse)
async def get_public_tenant(
    tenant_id: uuid.UUID,
    tenant: Annotated[Tenant, Depends(verify_share_token)],
):
    """Return the tenant's display name for the share-portal brand panel."""
    return PublicTenantResponse(
        id=tenant.id, name=tenant.name, invite_code=tenant.invite_code
    )


@router.get("/tenants/{tenant_id}/members", response_model=list[PublicMemberResponse])
async def list_tenant_members_public(
    tenant_id: uuid.UUID,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    service: Annotated[GhostService, Depends(_get_service)],
):
    """List member names for public selection. Requires share_token query param."""
    members = await service.list_public_members(tenant_id)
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
    service: Annotated[GhostService, Depends(_get_service)],
):
    """Verify PIN and return a restricted JWT. Requires share_token query param."""
    if not check_verify(_client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verify attempts. Try again later.",
        )

    try:
        member = await service.verify_pin(data.member_id, data.pin)
    except GhostNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Member not found") from exc
    except GhostStateError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GhostAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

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
    service: Annotated[GhostService, Depends(_get_service)],
):
    """Set initial PIN after phone verification. Requires share_token query param."""
    if not check_set_pin(_client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many set-pin attempts. Try again later.",
        )

    try:
        await service.set_initial_pin(data.member_id, data.phone, data.pin)
    except GhostNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except GhostStateError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GhostAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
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
    db: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[GhostService, Depends(_get_service)],
):
    """Change a ghost member's PIN. Phase 04 endpoint + Phase 09 audit."""
    if not check_change_pin(str(member.id)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many change-pin attempts. Try again later.",
        )

    try:
        updated = await service.change_pin(
            member_id=member.id,
            tenant_id=tenant_id,
            share_token=share_token,
            old_pin=data.old_pin,
            new_pin=data.new_pin,
        )
    except GhostAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except GhostNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    await write_activity(
        db=db,
        tenant_id=tenant_id,
        actor_id=updated.id,
        event="pin.changed",
        payload={"member_id": str(updated.id)},
    )
    return {"message": "PIN changed successfully"}
