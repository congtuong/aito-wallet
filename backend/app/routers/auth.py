import base64
import json
import secrets
import uuid
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.jwt import create_token, verify_token
from app.config import settings
from app.database import get_db
from app.middleware.register_rate_limit import (
    check_resend_code,
    check_send_code,
)
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    EmailDispatchResponse,
    ForgotPasswordRequest,
    GhostLoginRequest,
    LoginRequest,
    MessageResponse,
    ResendCodeRequest,
    ResetPasswordRequest,
    SendCodeRequest,
    TokenRefreshRequest,
    UserBankAccountResponse,
    UserBankAccountUpdate,
    UserResponse,
    UserWebhookSecretResponse,
    VerifyCodeRequest,
)
from app.services.auth.errors import (
    CodeExpiredError,
    CodeInvalidError,
    EmailAlreadyRegisteredError,
    PinRequiredError,
)
from app.services.auth.oauth_client import (
    GoogleOAuthClient,
    OAuthExchangeError,
    OAuthNotConfiguredError,
)
from app.services.auth.service import AuthService
from app.services.auth.verification_service import VerificationService
from app.shared.repository import SQLAlchemyRepository
from app.shared.client_ip import resolve_client_ip
from app.shared.dependencies import SessionContext, get_session_context
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.auth.ghost_login import GhostLoginError, GhostLoginService

router = APIRouter(prefix="/api/auth", tags=["auth"])
security = HTTPBearer()


async def get_auth_repository(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> SQLAlchemyRepository:
    return SQLAlchemyRepository(User, session)


async def get_auth_service(
    repository: Annotated[SQLAlchemyRepository, Depends(get_auth_repository)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AuthService:
    return AuthService(repository, session)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    try:
        return await service.get_current_user(credentials.credentials)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )


def _issue_token_pair(user: User) -> dict[str, str]:
    """Mint a fresh access + refresh pair for the user row."""
    extra = {"password_version": user.password_version}
    return {
        "access_token": create_token(
            str(user.id), token_type="access", extra_payload=extra
        ),
        "refresh_token": create_token(
            str(user.id),
            minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
            token_type="refresh",
            extra_payload=extra,
        ),
    }


@router.post(
    "/register/send-code",
    response_model=EmailDispatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_register_code(
    data: SendCodeRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
):
    """Step 1 of two-step registration.

    Generates a 6-digit verification code, stores the hash + 15-minute
    TTL on the (new or refreshed) user row, and dispatches the email
    through ARQ. Always returns 202 — never leaks whether the email is
    already registered.
    """
    if not check_send_code(data.email):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="rate_limited",
        )
    verification = VerificationService(session)
    # We don't have the real password yet — placeholder hash. ``verify_code``
    # overwrites with the real hash right before claiming.
    await verification.send_code(
        email=data.email,
        name=data.name,
        password="pending",  # pragma: allowlist secret
    )
    await session.commit()
    return EmailDispatchResponse(email_sent=True)


@router.post("/register/verify-code", response_model=AuthResponse)
async def verify_register_code(
    data: VerifyCodeRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
):
    """Step 2 — atomic code claim + (optional) share-token attach.

    Returns the JWT pair so the frontend can store tokens and route to
    ``/t/new`` (direct signup) or ``/t/<id>/telegram-link`` (share flow).
    """
    verification = VerificationService(session)
    try:
        user, join_result = await verification.verify_code(
            email=data.email,
            code=data.code,
            share_token=data.share_token,
            tenant_id=data.tenant_id,
            pin=data.pin,
            phone=data.phone,
        )
    except CodeInvalidError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="code_invalid"
        )
    except CodeExpiredError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="code_expired"
        )
    except EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="email_taken"
        )
    except PinRequiredError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="pin_required"
        )
    except ValueError as exc:
        msg = str(exc)
        if msg == "Invalid share token":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=msg)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    # Real password overwrite. ``verify_code`` already nulled the code
    # columns; we now write the real hash + the user-supplied name in
    # case it changed between send_code and verify.
    #
    # The /verify-email re-verify page (already-logged-in user) sends
    # ``password=""`` because it never collected the password a second
    # time — the row already holds the real hash from the original
    # send_code. Skip the overwrite in that case so we don't blank the
    # hash. Same for ``name``: an empty string means "no change".
    from app.auth.password import hash_password

    update_values: dict[str, object] = {}
    if data.password:
        update_values["password_hash"] = hash_password(data.password)
    if data.name:
        update_values["name"] = data.name
    if data.phone:
        update_values["phone"] = data.phone
    if update_values:
        # ``synchronize_session=False`` skips the ORM's in-Python
        # session-sync pass — which would otherwise trip on the tz
        # mismatch between the naive ``email_verified_at`` we just
        # wrote in ``verify_code`` and the tz-aware column type.
        await session.execute(
            User.__table__.update()
            .where(User.id == user.id)
            .values(**update_values)
            .execution_options(synchronize_session=False)
        )
        if "name" in update_values:
            user.name = data.name
        if "phone" in update_values:
            user.phone = data.phone

    tokens = _issue_token_pair(user)
    return AuthResponse(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        token=tokens["access_token"],
        user_id=user.id,
        name=user.name,
        email=user.email,
        tenant_id=join_result.tenant_id,
        member_id=join_result.member_id,
    )


@router.post(
    "/register/resend-code",
    response_model=EmailDispatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def resend_register_code(
    data: ResendCodeRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
):
    """Refresh code + TTL using the resend bucket (1/min)."""
    if not check_resend_code(data.email):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="rate_limited",
        )
    verification = VerificationService(session)
    await verification.resend_code(email=data.email)
    await session.commit()
    return EmailDispatchResponse(email_sent=True)


@router.post("/login", response_model=AuthResponse)
async def login(
    data: LoginRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    try:
        res = await service.login(data.email, data.password)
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
    session: Annotated[AsyncSession, Depends(get_db)],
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
        from app.auth.jwt import verify_token
        from app.services.auth.ghost_login import verify_member_auth_version

        payload = verify_token(data.refresh_token, expected_type="refresh")
        await verify_member_auth_version(payload, session)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Member session invalidated",
        )

    # Get user to return in response
    payload = verify_token(res["access_token"])
    user_id = uuid.UUID(payload["sub"])

    repository = service._repository
    user = await repository.get_by_id(user_id)

    if user is None:
        # Ghost session — ``sub`` is the member id, so there is no user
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


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def forgot_password(
    data: ForgotPasswordRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
    session: Annotated[AsyncSession, Depends(get_db)],
):
    session.info["defer_password_reset_email"] = True
    dispatch = await service.request_password_reset(data.email)
    if dispatch is not None:

        async def send_reset_email() -> None:
            try:
                await service.send_password_reset_email(dispatch)
            except Exception:
                await service.restore_password_reset_after_failed_delivery(dispatch)
                await session.commit()

        session.info.setdefault("post_commit_tasks", []).append(send_reset_email)
    return MessageResponse(message="If the email exists, a reset link has been sent.")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    data: ResetPasswordRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    try:
        await service.reset_password(data.token, data.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return MessageResponse(message="Password reset successful.")


@router.post("/me/change-password", response_model=MessageResponse)
async def change_password(
    data: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    try:
        await service.change_password(
            current_user.id,
            current_password=data.current_password,
            new_password=data.new_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return MessageResponse(message="Password changed successfully.")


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
        )

    member = session.member
    assert member is not None  # get_session_context guarantees one of the two
    return UserResponse(
        id=member.id,
        email="",
        name=member.name,
        phone=member.phone,
        created_at=member.created_at.isoformat(),
        email_verified=True,
        is_ghost=True,
        member_id=member.id,
        tenant_id=member.tenant_id,
        role=member.role,
    )


@router.get("/me/bank-account", response_model=UserBankAccountResponse)
async def get_my_bank_account(
    current_user: Annotated[User, Depends(get_current_user)],
):
    return UserBankAccountResponse(
        bank_bin=current_user.bank_bin,
        bank_account_number=current_user.bank_account_number,
        bank_account_name=current_user.bank_account_name,
        is_configured=all(
            [
                current_user.bank_bin,
                current_user.bank_account_number,
                current_user.bank_account_name,
            ]
        ),
    )


@router.patch("/me/bank-account", response_model=UserBankAccountResponse)
async def update_my_bank_account(
    data: UserBankAccountUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    try:
        user = await service.update_bank_account(
            current_user.id,
            bank_bin=data.bank_bin,
            bank_account_number=data.bank_account_number,
            bank_account_name=data.bank_account_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return UserBankAccountResponse(
        bank_bin=user.bank_bin,
        bank_account_number=user.bank_account_number,
        bank_account_name=user.bank_account_name,
        is_configured=all(
            [
                user.bank_bin,
                user.bank_account_number,
                user.bank_account_name,
            ]
        ),
    )


@router.get("/me/webhook-secret", response_model=UserWebhookSecretResponse)
async def get_my_webhook_secret(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    """Get the current user's webhook secret."""
    secret = await service.get_webhook_secret(current_user.id)
    if secret is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No webhook secret configured",
        )
    return UserWebhookSecretResponse(webhook_secret=secret)


@router.post("/me/webhook-secret/regenerate", response_model=UserWebhookSecretResponse)
async def regenerate_my_webhook_secret(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    """Regenerate the current user's webhook secret."""
    new_secret = await service.regenerate_webhook_secret(current_user.id)
    return UserWebhookSecretResponse(webhook_secret=new_secret)


# -------- Ghost Portal --------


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
    session: Annotated[AsyncSession, Depends(get_db)],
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
    from app.services.cache.service import CacheUnavailableError, RedisCacheService

    service = GhostLoginService(session, cache=RedisCacheService(strict=True))
    ip = resolve_client_ip(request)
    ua = request.headers.get("user-agent", "unknown")
    try:
        result = await service.login(
            share_token=data.share_token,
            member_id=uuid.UUID(data.member_id),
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
        raise HTTPException(
            status_code=_GHOST_LOGIN_STATUS_MAP[exc.code],
            detail=exc.code,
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
    )


# -------- Google OAuth --------


# Reuse the VerificationService path so password + OAuth rows follow the
# same persistence contract. ``register_or_login_oauth`` handles auto-link
# + new-user insert atomically.
async def _complete_oauth_with_session(
    session: AsyncSession,
    *,
    claims: dict,
    share_token: str | None,
    tenant_id_str: str | None,
    pin: str | None,
):
    verification = VerificationService(session)
    tenant_uuid = uuid.UUID(tenant_id_str) if tenant_id_str else None
    return await verification.register_or_login_oauth(
        provider="google",
        subject=str(claims["sub"]),
        email=str(claims["email"]),
        name=str(claims.get("name") or claims["email"]),
        share_token=share_token,
        tenant_id=tenant_uuid,
        pin=pin,
    )


def _set_oauth_state_cookie(response: RedirectResponse, payload: dict) -> None:
    """Encode payload as URL-safe base64 JSON and set as Lax cookie."""
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    response.set_cookie(
        key="oauth_state",
        value=token,
        max_age=600,  # 10-minute TTL — covers the slowest consent click
        httponly=False,  # frontend reads back via the /oauth-callback page
        samesite="lax",
        path="/",
    )


def _read_oauth_state_cookie(value: str | None) -> dict | None:
    if not value:
        return None
    try:
        padded = value + "=" * (-len(value) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii"))
        parsed = json.loads(decoded.decode("utf-8"))
    except (ValueError, TypeError, json.JSONDecodeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _build_oauth_callback_redirect(
    *,
    user: User,
    member_id: uuid.UUID | None,
    tenant_id: uuid.UUID | None,
) -> RedirectResponse:
    """302 to the frontend ``/oauth-callback`` page with user context."""
    params = {
        "user_id": str(user.id),
        "name": user.name,
        "email": user.email,
    }
    if tenant_id is not None:
        params["tenant_id"] = str(tenant_id)
    if member_id is not None:
        params["member_id"] = str(member_id)
    target = f"{settings.FRONTEND_URL}/oauth-callback?{_urlencode(params)}"
    response = RedirectResponse(url=target, status_code=status.HTTP_302_FOUND)
    response.delete_cookie("oauth_state", path="/")
    return response


def _urlencode(params: dict) -> str:
    """Tiny URL-encoder for ASCII-only keys/values (uuid, name, email)."""
    from urllib.parse import urlencode as _urlencode

    return _urlencode({k: v for k, v in params.items() if v is not None})


@router.get("/google/login")
async def google_login(
    share_token: str | None = Query(default=None),
    tenant_id: str | None = Query(default=None),
    pin: str | None = Query(default=None),
):
    """Mint a CSRF state, persist the share context, redirect to Google."""
    client = GoogleOAuthClient()
    if not client.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="oauth_not_configured",
        )
    state = secrets.token_urlsafe(32)
    location = client.authorize_url(state=state)
    response = RedirectResponse(url=location, status_code=status.HTTP_302_FOUND)
    _set_oauth_state_cookie(
        response,
        {
            "state": state,
            "share_token": share_token,
            "tenant_id": tenant_id,
            "pin": pin,
        },
    )
    return response


@router.get("/google/callback")
async def google_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    oauth_state: Annotated[str | None, Cookie(alias="oauth_state")] = None,
    session: AsyncSession = Depends(get_db),
):
    """Validate state, mint JWT pair, redirect to ``/oauth-callback``."""
    if not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="oauth_code_missing"
        )
    payload = _read_oauth_state_cookie(oauth_state)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="oauth_state_missing"
        )
    expected_state = payload.get("state")
    if not isinstance(expected_state, str) or expected_state != (state or ""):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="oauth_state_invalid"
        )

    share_token = payload.get("share_token") or None
    tenant_id_str = payload.get("tenant_id") or None
    pin = payload.get("pin") or None

    client = GoogleOAuthClient()
    try:
        claims = await client.exchange_code(code=code)
    except OAuthNotConfiguredError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="oauth_not_configured",
        )
    except OAuthExchangeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="oauth_exchange_failed",
        ) from exc

    try:
        user, join_result = await _complete_oauth_with_session(
            session,
            claims=claims,
            share_token=share_token,
            tenant_id_str=tenant_id_str,
            pin=pin,
        )
    except PinRequiredError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="pin_required"
        )
    except ValueError as exc:
        msg = str(exc)
        if msg == "Invalid share token":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=msg)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    tokens = _issue_token_pair(user)
    response = _build_oauth_callback_redirect(
        user=user,
        member_id=join_result.member_id,
        tenant_id=join_result.tenant_id,
    )
    response.set_cookie(
        key="token",
        value=tokens["access_token"],
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        httponly=False,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=tokens["refresh_token"],
        max_age=settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        httponly=False,
        samesite="lax",
        path="/",
    )
    return response
