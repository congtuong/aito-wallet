import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.schemas.tenant import (
    TenantCreate,
    TenantResponse,
    TenantListResponse,
    TenantJoin,
    TenantUpdate,
    TenantSetPin,
)
from courtpay.services.tenants.service import TenantService
from courtpay.services.auth.errors import PinRequiredError
from courtpay.shared.dependencies import (
    SessionContext,
    get_admin_member,
    get_current_user,
    get_session_context,
)
from courtpay.dependencies import requires_verified_email
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.time import now_utc
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.tenant_telegram_group import TenantGroupLinkToken
from courtpay.models.user import User
from courtpay.schemas.tenant_telegram_group import TenantGroupLinkTokenResponse

router = APIRouter(prefix="/api/tenants", tags=["tenants"])


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    data: TenantCreate,
    current_user: Annotated[User, Depends(requires_verified_email)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Create a new tenant. The creator becomes the owner.

    Gated by ``requires_verified_email`` so only verified users can spin up
    new tenants. This keeps onboarding spam cheap (no DB row) and lets
    the cron delete unverified users cleanly.
    """
    service = TenantService(db)
    tenant = await service.create(current_user.id, data.name, data.pin)
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        invite_code=tenant.invite_code,
        has_pin=tenant.invite_pin is not None,
        created_at=tenant.created_at.isoformat(),
    )


@router.get("", response_model=list[TenantListResponse])
async def list_my_tenants(
    session: Annotated[SessionContext, Depends(get_session_context)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """List all tenants the current user is a member of.

    `invite_code` is intentionally NOT returned here — anyone with a valid
    session can call this endpoint, so exposing every tenant's invite code
    would let a member enumerate other tenants' join codes. Use the
    single-tenant GET (`/api/tenants/{id}`) when the invite code is needed.

    A ghost (PIN-only) member belongs to exactly one tenant, so the list
    holds that tenant.
    """
    if session.member is not None:
        tenant = await SQLAlchemyRepository(Tenant, db).get_by_id(
            session.member.tenant_id
        )
        if tenant is None:
            return []
        return [
            TenantListResponse(
                id=tenant.id,
                name=tenant.name,
                has_pin=tenant.invite_pin is not None,
                created_at=tenant.created_at.isoformat(),
            )
        ]

    current_user = session.user
    assert current_user is not None  # get_session_context guarantees one of the two
    service = TenantService(db)
    tenants = await service.list_for_user(current_user.id)
    return [
        TenantListResponse(
            id=t.id,
            name=t.name,
            has_pin=t.invite_pin is not None,
            created_at=t.created_at.isoformat(),
        )
        for t in tenants
    ]


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: uuid.UUID,
    session: Annotated[SessionContext, Depends(get_session_context)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Get a single tenant by ID. Callers must belong to it.

    The response carries the invite code, so it is membership-only: a
    signed-in stranger who learns a tenant UUID must not be handed its
    invitation secret.
    """
    if session.member is not None and session.member.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )
    if session.member is None:
        user = session.user
        assert user is not None  # get_session_context guarantees one of the two
        membership = await db.execute(
            select(TenantMember.id).where(
                TenantMember.tenant_id == tenant_id,
                TenantMember.user_id == user.id,
                TenantMember.archived_at.is_(None),
            )
        )
        if membership.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tenant not found",
            )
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
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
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
    current_user: Annotated[User, Depends(requires_verified_email)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Join a tenant using an invite code and optional PIN with 10-attempt rate limiting."""
    from courtpay.services.cache.service import RedisCacheService
    from courtpay.services.tenants.rate_limit import JoinRateLimiter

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
        member = await service.join(
            current_user.id,
            data.invite_code,
            data.pin,
            share_token=data.share_token,
            tenant_id=data.tenant_id,
        )
    except PinRequiredError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="pin_required",
        )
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
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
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
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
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
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Leave a tenant."""
    member_repo = SQLAlchemyRepository(TenantMember, db)
    members = await member_repo.get_all(tenant_id=tenant_id, user_id=current_user.id)
    if not members:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not a member of this tenant",
        )

    service = TenantService(db)
    try:
        await service.leave(members[0].id, tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.delete("/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tenant(
    tenant_id: uuid.UUID,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Delete a tenant. Only the owner can delete (enforced in service)."""
    service = TenantService(db)
    try:
        await service.delete(tenant_id, admin_member.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))


@router.post(
    "/{tenant_id}/telegram/group-link-token",
    response_model=TenantGroupLinkTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_group_link_token(
    tenant_id: uuid.UUID,
    admin_member: Annotated[TenantMember, Depends(get_admin_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Generate a single-use 10-minute token for `/link_group` in Telegram.

    Owner/admin only. The token is consumed by the bot's `/link_group`
    command to bind the current Telegram chat to this tenant. Each token
    is bound to the issuing `admin_member` so audit logs can show who
    triggered the link.
    """
    import secrets
    from datetime import timedelta

    if admin_member.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin member does not belong to this tenant",
        )

    # ``created_by_user_id`` is a NOT NULL FK to users.id. Ghost-row
    # admins have no linked User, so disallow them at the route layer
    # (they can still pin-reset, but the audit log can record the
    # TenantMember actor; the link-token creator must be a real user).
    if admin_member.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ghost admins cannot create group-link tokens",
        )

    token = secrets.token_urlsafe(24)
    expires_at = now_utc() + timedelta(minutes=10)

    link_token = TenantGroupLinkToken(
        tenant_id=tenant_id,
        token=token,
        created_by_user_id=admin_member.user_id,
        expires_at=expires_at,
    )
    db.add(link_token)
    await db.commit()
    await db.refresh(link_token)

    return TenantGroupLinkTokenResponse(
        token=link_token.token,
        expires_at=link_token.expires_at,
    )
