"""The password routes.""

Forgetting, resetting and changing a password.
"""

from __future__ import annotations

from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from courtpay.database import get_db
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
