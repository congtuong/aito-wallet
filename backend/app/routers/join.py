"""Anonymous QR-join endpoints.

All three endpoints share the ``share_token`` gating from
``verify_share_token`` and are rate-limited per action in
``app.middleware.ghost_rate_limit``.
"""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.ghost_rate_limit import (
    check_join_claim,
    check_join_phone_match,
    check_join_pin_verify,
)
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.auth import AuthResponse
from app.schemas.join import (
    JoinClaimRequest,
    JoinGhostMatch,
    JoinPhoneCheckRequest,
    JoinPhoneCheckResponse,
    JoinVerifyPinRequest,
    JoinVerifyPinResponse,
)
from app.services.auth.service import AuthService
from app.services.join import JoinService
from app.shared.dependencies import verify_share_token
from app.shared.repository import SQLAlchemyRepository

router = APIRouter(prefix="/api/join", tags=["join"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/check-phone", response_model=JoinPhoneCheckResponse)
async def check_join_phone(
    data: JoinPhoneCheckRequest,
    request: Request,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    tenant_id: uuid.UUID,
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token")],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Look up active ghosts across the scanned tenant for the phone."""
    if not check_join_phone_match(_client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many phone-check attempts. Try again later.",
        )
    service = JoinService(db)
    matches = await service.check_phone(tenant_id, data.phone)
    return JoinPhoneCheckResponse(
        matches=[JoinGhostMatch(**m) for m in matches]
    )


@router.post("/verify-pin", response_model=JoinVerifyPinResponse)
async def verify_join_pin(
    data: JoinVerifyPinRequest,
    request: Request,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    tenant_id: uuid.UUID,
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token")],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Verify a ghost's PIN before claim. Defense in depth."""
    if not check_join_pin_verify(_client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verify attempts. Try again later.",
        )
    service = JoinService(db)
    try:
        ok = await service.verify_pin(tenant_id, data.member_id, data.pin)
    except LookupError:
        raise HTTPException(status_code=404, detail="Ghost not found")
    except ValueError as exc:
        msg = str(exc)
        if msg == "PIN not set":
            raise HTTPException(status_code=400, detail=msg)
        raise HTTPException(status_code=400, detail=msg)
    if not ok:
        raise HTTPException(status_code=401, detail="Invalid PIN")
    return JoinVerifyPinResponse(verified=True)


@router.post(
    "/claim",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
async def claim_join(
    data: JoinClaimRequest,
    request: Request,
    _tenant: Annotated[Tenant, Depends(verify_share_token)],
    tenant_id: uuid.UUID,
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token")],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create the User, link the ghost, return AuthResponse."""
    if not check_join_claim(str(data.member_id)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many claim attempts. Try again later.",
        )
    service = JoinService(db)
    try:
        user, _member = await service.claim(
            tenant_id=tenant_id,
            member_id=data.member_id,
            email=data.email,
            password=data.password,
            name=data.name,
            pin=data.pin,
        )
    except LookupError:
        raise HTTPException(status_code=409, detail="Ghost already claimed")
    except ValueError as exc:
        msg = str(exc)
        if msg == "Email already registered":
            raise HTTPException(status_code=409, detail=msg)
        if msg == "Invalid PIN":
            raise HTTPException(status_code=401, detail=msg)
        raise HTTPException(status_code=400, detail=msg)

    auth = AuthService(SQLAlchemyRepository(User, db), db)
    tokens = await auth.login(data.email, data.password)
    return AuthResponse(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        token=tokens["access_token"],
        user_id=user.id,
        name=user.name,
        email=user.email,
    )