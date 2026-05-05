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

    Uses TelegramLink.active_tenant_id to resolve the correct membership
    when a user belongs to multiple tenants. Falls back to first membership
    when active_tenant_id is NULL (backward compatible).

    Args:
        db: Database session
        telegram_user_id: Telegram user ID

    Returns:
        Member dict with tenant_id, member_id, member_name, link or None
    """
    from app.models.tenant_member import TenantMember

    # Find the TelegramLink first
    link_stmt = select(TelegramLink).where(
        TelegramLink.telegram_user_id == str(telegram_user_id)
    )
    link_result = await db.execute(link_stmt)
    link = link_result.scalar_one_or_none()

    if not link:
        return None

    # Resolve member based on active_tenant_id
    if link.active_tenant_id:
        member_stmt = select(TenantMember).where(
            TenantMember.user_id == link.user_id,
            TenantMember.tenant_id == link.active_tenant_id,
        )
        member_result = await db.execute(member_stmt)
        member = member_result.scalar_one_or_none()
    else:
        # No active tenant set — auto-resolve
        member_stmt = (
            select(TenantMember)
            .where(TenantMember.user_id == link.user_id)
            .order_by(TenantMember.joined_at.asc())
        )
        member_result = await db.execute(member_stmt)
        members = list(member_result.scalars().all())

        if len(members) == 0:
            return None
        elif len(members) == 1:
            # Auto-set the only membership as active
            member = members[0]
            link.active_tenant_id = member.tenant_id
            await db.flush()
        else:
            # Multiple memberships — signal that user must choose
            return {
                "id": None,
                "tenant_id": None,
                "member_name": None,
                "link": link,
                "requires_tenant_switch": True,
            }

    if not member:
        return None

    return {
        "id": member.id,
        "tenant_id": member.tenant_id,
        "member_name": member.name,
        "link": link,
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


async def get_user_tenants(
    db: AsyncSession,
    telegram_user_id: int,
) -> list[dict[str, Any]]:
    """List all tenants a Telegram user belongs to.

    Args:
        db: Database session
        telegram_user_id: Telegram user ID

    Returns:
        List of dicts with tenant_id, tenant_name, member_id, member_name, role
    """
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    stmt = (
        select(Tenant, TenantMember)
        .join(TenantMember, Tenant.id == TenantMember.tenant_id)
        .join(TelegramLink, TelegramLink.user_id == TenantMember.user_id)
        .where(TelegramLink.telegram_user_id == str(telegram_user_id))
        .order_by(Tenant.name.asc())
    )
    result = await db.execute(stmt)
    rows = result.all()

    return [
        {
            "tenant_id": tenant.id,
            "tenant_name": tenant.name,
            "member_id": member.id,
            "member_name": member.name,
            "role": member.role,
        }
        for tenant, member in rows
    ]


async def set_active_tenant(
    db: AsyncSession,
    link: TelegramLink,
    tenant_id: uuid.UUID,
) -> None:
    """Set the active tenant for a Telegram link.

    Resets active_session_id when switching tenants.

    Args:
        db: Database session
        link: TelegramLink instance
        tenant_id: Tenant ID to set as active
    """
    link.active_tenant_id = tenant_id
    link.active_session_id = None
    await db.flush()


async def set_active_session(
    db: AsyncSession,
    link: TelegramLink,
    session_id: uuid.UUID,
) -> None:
    """Set the active session for a Telegram link.

    Args:
        db: Database session
        link: TelegramLink instance
        session_id: AgentSession ID to set as active
    """
    link.active_session_id = session_id
    await db.flush()
