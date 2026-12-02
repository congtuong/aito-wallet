"""Telegram router for account linking and webhooks."""
import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Header, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from telegram import Update

from courtpay_agents.auth import get_current_user, verify_tenant_member
from courtpay_agents.config import settings
from courtpay_agents.database import get_db
from courtpay_agents.telegram_bot.auth import create_link_token
from courtpay_agents.telegram_bot.bot import get_telegram_application

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/telegram", tags=["telegram"])

class LinkTokenResponse(BaseModel):
    """Response model for link token."""
    token: str
    bot_username: str

class TelegramStatusResponse(BaseModel):
    """Response model for telegram status."""
    is_linked: bool
    telegram_user_id: str | None = None
    telegram_chat_id: str | None = None

@router.get("/link-token", response_model=LinkTokenResponse)
async def get_link_token(
    tenant_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: dict = Depends(get_current_user),
):
    """Generate a temporary linking token for Telegram.

    Args:
        tenant_id: Tenant ID
        db: Database session
        user: Authenticated user
    """
    # Verify user is a member of the tenant
    await verify_tenant_member(tenant_id, user, db)

    token = await create_link_token(db, user["user_id"], uuid.UUID(tenant_id))

    # In a real app, you'd get the bot username from env or bot instance
    import os
    bot_username = os.getenv("TELEGRAM_BOT_USERNAME", "YangLakeDebtBot") # Default fallback

    return LinkTokenResponse(token=token, bot_username=bot_username)

@router.get("/status", response_model=TelegramStatusResponse)
async def get_telegram_status(
    tenant_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: dict = Depends(get_current_user),
):
    """Check if the current user is linked to Telegram in this tenant.

    Args:
        tenant_id: Tenant ID
        db: Database session
        user: Authenticated user
    """
    # Verify user is a member of the tenant
    await verify_tenant_member(tenant_id, user, db)

    # This checks for ANY telegram link for this user
    from courtpay_agents.models.telegram_link import TelegramLink
    from sqlalchemy import select

    stmt = select(TelegramLink).where(TelegramLink.user_id == user["user_id"])
    result = await db.execute(stmt)
    link = result.scalar_one_or_none()

    if not link:
        return TelegramStatusResponse(is_linked=False)

    return TelegramStatusResponse(
        is_linked=True,
        telegram_user_id=link.telegram_user_id,
        telegram_chat_id=link.telegram_chat_id,
    )


def _validate_webhook_request(x_telegram_bot_api_secret_token: str | None) -> None:
    """Check the webhook mode and the shared secret token."""
    if settings.TELEGRAM_MODE != "webhook":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telegram bot is not configured in webhook mode"
        )

    # Fail closed: without a secret every caller could forge updates (and
    # with them the sender ids the bot trusts), so refuse to process at all.
    if not settings.TELEGRAM_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Telegram webhook secret is not configured"
        )

    if x_telegram_bot_api_secret_token != settings.TELEGRAM_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid webhook secret token"
        )


async def _enqueue_telegram_update(request: Request, application) -> None:
    """Parse the incoming update and push it into the bot's update queue."""
    try:
        update_json = await request.json()
        update = Update.de_json(data=update_json, bot=application.bot)
        # One line per delivery: without it a dropped update leaves no trace,
        # and "the bot ignored my photo" cannot be told apart from "the update
        # never arrived".
        kind = next(
            (
                name
                for name in (
                    "message",
                    "edited_message",
                    "channel_post",
                    "edited_channel_post",
                    "callback_query",
                    "inline_query",
                    "my_chat_member",
                )
                if getattr(update, name, None) is not None
            ),
            "other",
        )
        message = getattr(update, "effective_message", None)
        chat = getattr(update, "effective_chat", None)
        logger.info(
            "Webhook update %s kind=%s chat=%s chat_type=%s photo_res=%s text=%s",
            update.update_id,
            kind,
            getattr(chat, "id", None),
            getattr(chat, "type", None),
            len(getattr(message, "photo", None) or []) if message else 0,
            len(getattr(message, "text", None) or "") if message else 0,
        )
        # Put the update in python-telegram-bot's internal queue
        await application.update_queue.put(update)
    except Exception as e:
        logger.error("Failed to enqueue Telegram update: %s", e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Telegram update payload"
        )


@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(None, alias="X-Telegram-Bot-Api-Secret-Token")
):
    """Receive and process incoming Telegram webhook updates securely."""
    _validate_webhook_request(x_telegram_bot_api_secret_token)

    application = get_telegram_application()
    if not application:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram bot application is not initialized"
        )

    await _enqueue_telegram_update(request, application)

    return {"status": "ok"}
