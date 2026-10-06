import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.jwt import verify_token
from app.database import get_db
from app.middleware.register_rate_limit import check_register
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    TokenRefreshRequest,
    UserBankAccountResponse,
    UserBankAccountUpdate,
    UserResponse,
    UserWebhookSecretResponse,
)
from app.services.auth.service import AuthService
from app.services.auth.errors import PinRequiredError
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


@router.post("/register", response_model=AuthResponse)
async def register(
    data: RegisterRequest,
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
    session: Annotated[AsyncSession, Depends(get_db)],
):
    # Bound bulk account creation so the silent phone collapse does not become
    # an oracle — the limiter is the throughput brake.
    client_ip = request.client.host if request.client else "unknown"
    if not check_register(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts. Try again later.",
        )

    try:
        user, join_result = await service.register(
            email=data.email,
            password=data.password,
            name=data.name,
            phone=data.phone,
            share_token=data.share_token,
            tenant_id=data.tenant_id,
            pin=data.pin,
        )
    except PinRequiredError:
        # Share-token join path: tenant has invite_pin and caller did not
        # supply one. Discriminator string lets the frontend reveal the
        # PIN field on the same form (no separate page transition).
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="pin_required",
        )
    except ValueError as e:
        # "Invalid share token" surfaces here too — map to 401 so the
        # frontend can show a "this link is no longer valid" empty state.
        msg = str(e)
        if msg == "Invalid share token":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=msg,
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg,
        )

    res = await service.login(data.email, data.password)
    return AuthResponse(
        access_token=res["access_token"],
        refresh_token=res["refresh_token"],
        token=res["access_token"],
        user_id=user.id,
        name=user.name,
        email=user.email,
        tenant_id=join_result.tenant_id,
        member_id=join_result.member_id,
    )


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
