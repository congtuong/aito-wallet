"""The signed-in user's own routes.""

The caller's bank account, webhook secret, and notification channels.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.user import User
from courtpay.routers.auth_dependencies import (
    get_auth_service,
    get_current_user,
)
from courtpay.schemas.auth import (
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
    PaymentPreferenceResponse,
    PaymentPreferenceUpdate,
    UserBankAccountResponse,
    UserBankAccountUpdate,
    UserWebhookSecretResponse,
)
from courtpay.services.auth.service import AuthService
from courtpay.services.notifications.preferences import (
    load_user_preferences,
    preference_state,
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
        momo_link=current_user.momo_link,
        preferred_bank_app=current_user.preferred_bank_app,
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
            momo_link=data.momo_link,
            preferred_bank_app=data.preferred_bank_app,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return UserBankAccountResponse(
        bank_bin=user.bank_bin,
        bank_account_number=user.bank_account_number,
        bank_account_name=user.bank_account_name,
        momo_link=user.momo_link,
        preferred_bank_app=user.preferred_bank_app,
        is_configured=all(
            [
                user.bank_bin,
                user.bank_account_number,
                user.bank_account_name,
            ]
        ),
    )


@router.patch("/me/payment-preference", response_model=PaymentPreferenceResponse)
async def update_my_payment_preference(
    data: PaymentPreferenceUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    """Remember the payer's app without touching their payout details.

    The payment dialog saves the first app the member picks, so they do not
    have to open Profile before their launcher is one tap.
    """
    try:
        user = await service.set_preferred_bank_app(
            current_user.id, data.preferred_bank_app
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return PaymentPreferenceResponse(preferred_bank_app=user.preferred_bank_app)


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


@router.get(
    "/me/notification-preferences",
    response_model=NotificationPreferencesResponse,
)
async def get_my_notification_preferences(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Return the caller's channel preferences and what is reachable today."""
    user = await session.get(User, current_user.id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )
    preferences = await load_user_preferences(session, user)
    return NotificationPreferencesResponse(**preference_state(preferences))


@router.patch(
    "/me/notification-preferences",
    response_model=NotificationPreferencesResponse,
)
async def update_my_notification_preferences(
    data: NotificationPreferencesUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Update the caller's optional channels. In-app is always on."""
    user = await session.get(User, current_user.id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

    if data.telegram is not None:
        user.notify_telegram = data.telegram
    if data.email is not None:
        user.notify_email = data.email
    await session.flush()

    preferences = await load_user_preferences(session, user)
    return NotificationPreferencesResponse(**preference_state(preferences))
