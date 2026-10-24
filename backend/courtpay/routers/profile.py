"""The signed-in user's own routes.""

The caller's bank account and webhook secret.
"""

from __future__ import annotations

from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from courtpay.models.user import User
from courtpay.schemas.auth import (
    UserBankAccountResponse,
    UserBankAccountUpdate,
    UserWebhookSecretResponse,
)
from courtpay.services.auth.service import AuthService
from courtpay.routers.auth_dependencies import (
    get_auth_service,
    get_current_user,
)


router = APIRouter(tags=["auth"])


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
