"""Telegram router for account linking."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, verify_tenant_member
from app.database import get_db
from app.telegram_bot.auth import create_link_token, get_linked_member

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
    from app.models.telegram_link import TelegramLink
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
