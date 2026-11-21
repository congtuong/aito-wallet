"""The auth routes.

The route handlers are grouped by concern:

- ``registration`` — the email code, its verification, and the account it creates
- ``password`` — forgetting, resetting and changing a password
- ``profile`` — the caller's own bank account and webhook secret
- ``oauth`` — the Google OAuth flow

This module holds the routes that do not fit those groups (login, refresh, the
caller's own profile, the ghost login) and the dependencies they share.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import verify_token
from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.routers import (
    oauth as oauth_routes,
)
from courtpay.routers import (
    password as password_routes,
)
from courtpay.routers import (
    profile as profile_routes,
)
from courtpay.routers import (
    registration as registration_routes,
)

# The routers of the grouped concerns. They are included below so the
# application keeps seeing one /api/auth router.
from courtpay.routers.auth_dependencies import (
    get_auth_service,
)
from courtpay.services.auth.errors import PasswordNotSetError
from courtpay.schemas.auth import (
    AuthResponse,
    GhostLoginRequest,
    LoginRequest,
    TokenRefreshRequest,
    UserResponse,
)
from courtpay.services.auth.errors import EmailNotVerifiedError
from courtpay.services.auth.ghost_login import GhostLoginError, GhostLoginService
from courtpay.services.auth.service import AuthService
from courtpay.middleware.register_rate_limit import limiter
from courtpay.shared.client_ip import resolve_client_ip
from courtpay.utils.email import normalize_email
from courtpay.shared.dependencies import SessionContext, get_session_context
from courtpay.shared.repository import SQLAlchemyRepository

router = APIRouter(prefix="/api/auth", tags=["auth"])

# The grouped concerns are mounted first: their paths are more specific
# than the "/me" route below, and FastAPI matches in registration order.
router.include_router(registration_routes.router)
router.include_router(password_routes.router)
router.include_router(profile_routes.router)
router.include_router(oauth_routes.router)


#: A password guess costs one query, so the only thing standing between an
#: attacker and unlimited attempts is this window. Split into two buckets:
#: per-account (distributed guessing at one address) and per-IP (spraying many
#: addresses from one host). Both must allow the call.
LOGIN_ACCOUNT_LIMIT = 10
LOGIN_IP_LIMIT = 30
LOGIN_WINDOW_SECONDS = 900


def _login_rate_limited(request: Request, email: str) -> bool:
    """True when this (account, IP) pair has spent its login allowance."""
    account = normalize_email(email) or email
    ip = resolve_client_ip(request)
    # IP first: an attacker rotating addresses must not be able to allocate one
    # account bucket per guess once their IP allowance is gone.
    if not limiter.check("login_ip", ip, LOGIN_IP_LIMIT, LOGIN_WINDOW_SECONDS):
        return True
    return not limiter.check(
        "login_account", account, LOGIN_ACCOUNT_LIMIT, LOGIN_WINDOW_SECONDS
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    data: LoginRequest,
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    if _login_rate_limited(request, data.email):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="rate_limited",
            headers={"Retry-After": str(LOGIN_WINDOW_SECONDS)},
        )
    try:
        res = await service.login(data.email, data.password)
    except EmailNotVerifiedError:
        # The client needs a discriminator it can route on: this address
        # has an account, it just has to be confirmed first.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="email_not_verified",
        )
    except PasswordNotSetError:
        # Confirmed account with no password: it was created by an OAuth
        # sign-in. "Verify your email" would be wrong and a dead end.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="password_not_set",
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Get user to return in response
    payload = verify_token(res["access_token"])
    user_id = uuid.UUID(payload["sub"])

    repository = service._repository
    user = await repository.get_by_id(user_id)

    return AuthResponse(
        access_token=res["access_token"],
        refresh_token=res["refresh_token"],
        token=res["access_token"],
        user_id=user.id,
        name=user.name,
        email=user.email,
    )


@router.post("/refresh", response_model=AuthResponse)
async def refresh(
    data: TokenRefreshRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    try:
        res = await service.refresh(data.refresh_token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
        )
    # Ghost-portal safety net: when a refresh token carries a
    # ``member_id`` claim, the member row's counter must match or the
    # session is stale (PIN rotated, member merged, etc.).
    try:
        from courtpay.auth.jwt import verify_token
        from courtpay.services.auth.ghost_login import verify_member_auth_version

        payload = verify_token(data.refresh_token, expected_type="refresh")
        await verify_member_auth_version(payload, session)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Member session invalidated",
        )

    # Get user to return in response
    payload = verify_token(res["access_token"])

    if payload.get("ghost"):
        # A PIN session keeps its tenant/member identity across rotation:
        # the pair is still scoped to one membership, never the account.
        member = await SQLAlchemyRepository(TenantMember, session).get_by_id(
            uuid.UUID(str(payload["member_id"]))
        )
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
            )
        return AuthResponse(
            access_token=res["access_token"],
            refresh_token=res["refresh_token"],
            token=res["access_token"],
            user_id=member.user_id,
            name=member.name,
            email=member.email,
            tenant_id=member.tenant_id,
            member_id=member.id,
        )

    user_id = uuid.UUID(payload["sub"])

    repository = service._repository
    user = await repository.get_by_id(user_id)

    if user is None:
        # Legacy ghost token — ``sub`` is the member id, so there is no user
        # row to describe. The frontend already holds the member/tenant
        # ids; only the token pair changed.
        member = await SQLAlchemyRepository(TenantMember, session).get_by_id(user_id)
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
            )
        return AuthResponse(
            access_token=res["access_token"],
            refresh_token=res["refresh_token"],
            token=res["access_token"],
            user_id=None,
            name=member.name,
            email=None,
            tenant_id=member.tenant_id,
            member_id=member.id,
        )

    return AuthResponse(
        access_token=res["access_token"],
        refresh_token=res["refresh_token"],
        token=res["access_token"],
        user_id=user.id,
        name=user.name,
        email=user.email,
    )


@router.get("/me", response_model=UserResponse)
async def get_me(
    session: Annotated[SessionContext, Depends(get_session_context)],
):
    """Return the caller's identity.

    Ghost (PIN-only) members have no ``users`` row, so the session is
    described by the member row instead — the frontend needs those ids to
    render the portal session.
    """
    if session.user is not None:
        current_user = session.user
        return UserResponse(
            id=current_user.id,
            email=current_user.email,
            name=current_user.name,
            phone=current_user.phone,
            created_at=current_user.created_at.isoformat(),
            email_verified=current_user.email_verified_at is not None,
            preferred_bank_app=current_user.preferred_bank_app,
        )

    member = session.member
    assert member is not None  # get_session_context guarantees one of the two
    return UserResponse(
        id=member.id,
        email=member.email or "",
        name=member.name,
        phone=member.phone,
        created_at=member.created_at.isoformat(),
        email_verified=True,
        is_ghost=True,
        member_id=member.id,
        tenant_id=member.tenant_id,
        role=member.role,
    )


_GHOST_LOGIN_STATUS_MAP = {
    "invalid_pin": status.HTTP_401_UNAUTHORIZED,
    "invalid_share_token": status.HTTP_403_FORBIDDEN,
    "archived": status.HTTP_403_FORBIDDEN,
    "pin_required": status.HTTP_400_BAD_REQUEST,
    "locked": status.HTTP_423_LOCKED,
    "rate_limited": status.HTTP_429_TOO_MANY_REQUESTS,
}


@router.post("/ghost-login", response_model=AuthResponse)
async def ghost_login(
    data: GhostLoginRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> AuthResponse:
    """PIN-based auth for any active tenant member.

    Works for ghost rows (``user_id IS NULL``) and for linked
    real-user rows (alternate auth). The JWT carries ``sub=user_id``
    for the latter so main-app deps keep resolving.
    """
    # The rate-limit window and the lockout counter must survive across
    # requests — an in-process cache would reset on every call and the
    # limits would never trip. Redis is the shared store, the same one
    # the rest of the API uses for caching. It is strict: if Redis is
    # unreachable the limiter must not silently stop limiting, so the
    # request fails with 503 instead.
    from courtpay.services.cache.service import CacheUnavailableError, RedisCacheService

    service = GhostLoginService(session, cache=RedisCacheService(strict=True))
    ip = resolve_client_ip(request)
    ua = request.headers.get("user-agent", "unknown")
    # A malformed member_id used to raise ValueError out of the handler —
    # a 500 for what is really a bad credential. Parse it here and treat
    # it as unresolvable, so it comes back as invalid_pin like any other
    # unknown identifier.
    try:
        member_id = uuid.UUID(data.member_id) if data.member_id else None
    except (ValueError, AttributeError, TypeError):
        member_id = None
    try:
        result = await service.login(
            share_token=data.share_token,
            phone=data.phone,
            email=data.email,
            member_id=member_id,
            pin=data.pin,
            ip=ip,
            user_agent=ua,
        )
    except GhostLoginError as exc:
        # The service may have flushed a security-relevant state change
        # (the account-lockout flag) and written the audit row for this
        # attempt. The request ends with an error, and the session
        # dependency rolls back on exceptions — so both are committed
        # here: a failed login has to leave a trace, and a member that
        # was just locked out has to stay locked.
        await session.commit()
        headers = (
            {"Retry-After": str(exc.retry_after)}
            if exc.retry_after is not None
            else None
        )
        raise HTTPException(
            status_code=_GHOST_LOGIN_STATUS_MAP[exc.code],
            detail=exc.code,
            headers=headers,
        )
    except CacheUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="rate_limiter_unavailable",
        )
    return AuthResponse(
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
        token=result["access_token"],
        user_id=uuid.UUID(result["user_id"]) if result.get("user_id") else None,
        name=None,
        email=None,
        tenant_id=uuid.UUID(result["tenant_id"]),
        member_id=uuid.UUID(result["member_id"]),
        member_name=result.get("member_name"),
        member_phone=result.get("member_phone"),
        member_email=result.get("member_email"),
    )
