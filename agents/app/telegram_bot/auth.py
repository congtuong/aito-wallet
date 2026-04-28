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
    from app.models.tenant_member import TenantMember

    # Query telegram_links table joined with tenant_members
    stmt = (
        select(TelegramLink, TenantMember)
        .join(TenantMember, TelegramLink.user_id == TenantMember.user_id)
        .where(TelegramLink.telegram_user_id == str(telegram_user_id))
    )
    result = await db.execute(stmt)
    row = result.first()

    if not row:
        return None

    link, member = row

    # Get member details
    return {
        "id": member.id,
        "tenant_id": member.tenant_id,
        "member_name": member.name,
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
    from app.models.telegram_link_token import TelegramLinkToken

    # Generate secure token
    token = secrets.token_urlsafe(32)

    # Store token with expiration (1 hour)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

    link_token = TelegramLinkToken(
        token=token,
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=expires_at.replace(tzinfo=None), # Store as naive UTC
    )

    db.add(link_token)
    await db.commit()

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
    from app.models.telegram_link_token import TelegramLinkToken

    stmt = select(TelegramLinkToken).where(TelegramLinkToken.token == token)
    result = await db.execute(stmt)
    link_token = result.scalar_one_or_none()

    if not link_token or link_token.is_expired:
        return None

    return {
        "user_id": link_token.user_id,
        "tenant_id": link_token.tenant_id,
    }


async def link_telegram_account(
    db: AsyncSession,
    user_id: uuid.UUID,
    telegram_user_id: str,
    telegram_chat_id: str,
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
        user_id=user_id,
        telegram_chat_id=telegram_chat_id,
        telegram_user_id=telegram_user_id,
    )

    db.add(link)
    await db.commit()

    return link
