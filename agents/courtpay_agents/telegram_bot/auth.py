"""Telegram authentication - link Telegram users to members."""
import secrets
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.models.telegram_link import TelegramLink


async def _resolve_active_tenant_member(db: AsyncSession, link: TelegramLink):
    """The member of the link's active tenant."""
    from courtpay_agents.models.tenant_member import TenantMember

    member_stmt = select(TenantMember).where(
        TenantMember.user_id == link.user_id,
        TenantMember.tenant_id == link.active_tenant_id,
    )
    member_result = await db.execute(member_stmt)
    return member_result.scalar_one_or_none()


async def _resolve_first_membership(
    db: AsyncSession, link: TelegramLink
) -> tuple[Any, bool]:
    """The first membership of the linked user.

    The second value is True when the user has several memberships and must
    choose one (tenant switch).
    """
    from courtpay_agents.models.tenant_member import TenantMember

    member_stmt = (
        select(TenantMember)
        .where(TenantMember.user_id == link.user_id)
        .order_by(TenantMember.joined_at.asc())
    )
    member_result = await db.execute(member_stmt)
    members = list(member_result.scalars().all())

    if len(members) == 0:
        return None, False
    if len(members) == 1:
        # Auto-set the only membership as active
        member = members[0]
        link.active_tenant_id = member.tenant_id
        await db.flush()
        return member, False
    # Multiple memberships — signal that user must choose
    return None, True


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
        member = await _resolve_active_tenant_member(db, link)
    else:
        # No active tenant set — auto-resolve
        member, requires_tenant_switch = await _resolve_first_membership(db, link)
        if requires_tenant_switch:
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
    from courtpay_agents.models.telegram_link_token import TelegramLinkToken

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
    """Atomically claim a link token and return user info.

    Performs a single SQL UPDATE that requires:
      - token matches
      - used_at is NULL (not yet consumed)
      - expires_at is in the future

    Stamps `used_at` on success and returns user/tenant info. Returns
    None when the token is unknown, expired, or already consumed.

    Args:
        db: Database session
        token: Link token

    Returns:
        User info dict or None if invalid/expired/already-used
    """
    from courtpay_agents.models.telegram_link_token import TelegramLinkToken

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    claim_result = await db.execute(
        update(TelegramLinkToken)
        .where(
            TelegramLinkToken.token == token,
            TelegramLinkToken.used_at.is_(None),
            TelegramLinkToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(TelegramLinkToken.user_id, TelegramLinkToken.tenant_id)
    )
    row = claim_result.first()
    if row is None:
        return None
    return {"user_id": row.user_id, "tenant_id": row.tenant_id}


async def link_telegram_account(
    db: AsyncSession,
    user_id: uuid.UUID,
    telegram_user_id: str,
    telegram_chat_id: str,
) -> TelegramLink:
    """Link Telegram account to a member.

    Args:
        db: Database session
        user_id: Account the Telegram user belongs to
        telegram_user_id: Telegram user ID
        telegram_chat_id: Destination chat for this account's notifications

    Returns:
        TelegramLink instance

    Raises:
        ValueError: If this Telegram account is linked to a different member
    """
    # One Telegram account maps to one member. A row for the *same* member is
    # not a conflict: it is the relink path, and it is the only way a member
    # whose destination is wrong (a group chat saved before linking required a
    # private chat) can fix it.
    stmt = select(TelegramLink).where(TelegramLink.telegram_user_id == str(telegram_user_id))
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
        if existing.user_id != user_id:
            raise ValueError("Telegram account is already linked")
        existing.telegram_chat_id = str(telegram_chat_id)
        await db.commit()
        return existing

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
    from courtpay_agents.models.tenant import Tenant
    from courtpay_agents.models.tenant_member import TenantMember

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
