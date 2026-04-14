"""Telegram authentication - link Telegram users to members."""
import secrets
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.telegram_link import TelegramLink


async def get_linked_member(
    db: AsyncSession,
    telegram_user_id: int,
) -> dict[str, Any] | None:
    """Get linked member for a Telegram user.

    Args:
        db: Database session
        telegram_user_id: Telegram user ID

    Returns:
        Member dict with tenant_id, member_id, member_name or None
    """
    # Query telegram_links table
    stmt = select(TelegramLink).where(TelegramLink.telegram_user_id == str(telegram_user_id))
    result = await db.execute(stmt)
    link = result.scalar_one_or_none()

    if not link:
        return None

    # Get member details (user_id IS the member_id in TelegramLink)
    return {
        "id": link.user_id,
        "tenant_id": None,  # Would need to query tenant_members table
        "member_name": f"Member {link.user_id}",
    }


async def create_link_token(
    db: AsyncSession,
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> str:
    """Create a link token for Telegram account linking.

    Args:
        db: Database session
        user_id: User ID
        tenant_id: Tenant ID

    Returns:
        Link token string
    """
    # Generate secure token
    token = secrets.token_urlsafe(32)

    # Store token with expiration (24 hours)
    # In a real implementation, you'd have a link_tokens table
    # For now, return the token
    return token


async def verify_link_token(
    db: AsyncSession,
    token: str,
) -> dict[str, Any] | None:
    """Verify a link token and return user info.

    Args:
        db: Database session
        token: Link token

    Returns:
        User info dict or None if invalid/expired
    """
    # In a real implementation, check link_tokens table
    # For now, return None
    return None


async def link_telegram_account(
    db: AsyncSession,
    member_id: uuid.UUID,
    telegram_user_id: int,
    telegram_chat_id: int,
) -> TelegramLink:
    """Link Telegram account to a member.

    Args:
        db: Database session
        member_id: Member ID
        telegram_user_id: Telegram user ID
        telegram_chat_id: Telegram chat ID

    Returns:
        TelegramLink instance

    Raises:
        ValueError: If account is already linked
    """
    # Check if already linked
    stmt = select(TelegramLink).where(TelegramLink.telegram_user_id == str(telegram_user_id))
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
        raise ValueError("Telegram account is already linked")

    # Create link
    link = TelegramLink(
        user_id=member_id,  # Assuming member_id is the user_id
        telegram_chat_id=str(telegram_chat_id),
        telegram_user_id=str(telegram_user_id),
    )

    db.add(link)
    await db.flush()

    return link
