import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.jwt import create_token, verify_token
from app.config import settings
from app.database import get_db
from app.middleware.register_rate_limit import (
    check_resend_code,
    check_send_code,
)
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    EmailDispatchResponse,
    ForgotPasswordRequest,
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
from app.services.auth.service import AuthService
from app.services.auth.errors import (
    CodeExpiredError,
    CodeInvalidError,
    EmailAlreadyRegisteredError,
    PinRequiredError,
)
from app.services.auth.verification_service import VerificationService
from app.shared.repository import SQLAlchemyRepository
from sqlalchemy.ext.asyncio import AsyncSession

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
):
    try:
        res = await service.refresh(data.refresh_token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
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
    current_user: Annotated[User, Depends(get_current_user)],
):
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        name=current_user.name,
        phone=current_user.phone,
        created_at=current_user.created_at.isoformat(),
        email_verified=current_user.email_verified_at is not None,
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
