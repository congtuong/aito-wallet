"""The password routes.""

Forgetting, resetting and changing a password.
"""

from __future__ import annotations

from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, status
from courtpay.database import get_db
from courtpay.middleware.register_rate_limit import limiter
from courtpay.shared.client_ip import resolve_client_ip
from courtpay.utils.email import normalize_email
from courtpay.models.user import User
from courtpay.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    MessageResponse,
    ResetPasswordRequest,
)
from courtpay.services.auth.service import AuthService
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay.routers.auth_dependencies import (
    get_auth_service,
    get_current_user,
)


router = APIRouter(tags=["auth"])

#: A reset mail is an outbound email to an address the caller chose; without
#: a cap the endpoint is a free mail bomb and an account-existence probe at
#: scale. Per-address first, per-IP second.
FORGOT_EMAIL_LIMIT = 3
FORGOT_IP_LIMIT = 10
FORGOT_WINDOW_SECONDS = 3600

#: Token guesses are cheap to reject but not free: each one is a database read.
RESET_IP_LIMIT = 20
RESET_WINDOW_SECONDS = 3600


def _too_many_requests(window_seconds: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="rate_limited",
        headers={"Retry-After": str(window_seconds)},
    )


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def forgot_password(
    data: ForgotPasswordRequest,
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    # IP first: once this caller is over the allowance every further request is
    # refused before it can create a per-email bucket (fresh addresses would
    # otherwise allocate one bucket each).
    if not limiter.check(
        "forgot_ip",
        resolve_client_ip(request),
        FORGOT_IP_LIMIT,
        FORGOT_WINDOW_SECONDS,
    ):
        raise _too_many_requests(FORGOT_WINDOW_SECONDS)
    email_key = normalize_email(data.email) or data.email
    if not limiter.check(
        "forgot_email", email_key, FORGOT_EMAIL_LIMIT, FORGOT_WINDOW_SECONDS
    ):
        raise _too_many_requests(FORGOT_WINDOW_SECONDS)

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
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    if not limiter.check(
        "reset_ip", resolve_client_ip(request), RESET_IP_LIMIT, RESET_WINDOW_SECONDS
    ):
        raise _too_many_requests(RESET_WINDOW_SECONDS)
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
