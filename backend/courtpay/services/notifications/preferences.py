"""Per-user notification channel preferences and delivery availability.

A notification is one row per recipient; ``delivery_status`` carries one entry
per channel. This module decides which of those entries should exist:

* in-app is the primary surface and is always selected;
* Telegram and email are optional, and only usable when the account has the
  identity/config the transport needs (a private Telegram link, SMTP enabled,
  an account email).

Keeping the decision here means every producer gets the same rules without
having to know about Telegram links or SMTP configuration.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.config import settings
from courtpay.models.agents import TelegramLink
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User

ALL_CHANNELS: tuple[str, ...] = ("in_app", "telegram", "email")
EXTERNAL_CHANNELS: frozenset[str] = frozenset({"telegram", "email"})


@dataclass(frozen=True)
class ChannelPreferences:
    """One recipient's channel policy, plus what the transports can reach."""

    has_user: bool
    telegram: bool
    email: bool
    telegram_linked: bool
    email_address: str | None

    @property
    def telegram_available(self) -> bool:
        """Whether a Telegram message can be delivered right now."""
        return bool(settings.TELEGRAM_BOT_TOKEN) and self.telegram_linked

    @property
    def email_available(self) -> bool:
        """Whether an email can be delivered right now."""
        return bool(
            settings.EMAIL_ENABLED and settings.SMTP_HOST and self.email_address
        )


def _private_chat_conditions(user_id: uuid.UUID) -> tuple:
    """Predicates for a private Telegram DM.

    A group chat id starts with ``-``; personal debt messages must never be
    sent to a group. There may be several links per user (one Telegram account
    each), so every caller must treat the set as a set, never as one row.
    """
    return (
        TelegramLink.user_id == user_id,
        TelegramLink.telegram_chat_id.isnot(None),
        TelegramLink.telegram_chat_id != "",
        TelegramLink.telegram_chat_id.notlike("-%"),
    )


async def has_private_telegram_link(session: AsyncSession, user_id: uuid.UUID) -> bool:
    """Whether any of this user's links points at a private chat.

    ``EXISTS`` cannot raise ``MultipleResultsFound``: a second Telegram
    account must not abort the business transaction that enqueues a
    notification.
    """
    stmt = select(exists().where(*_private_chat_conditions(user_id)))
    return bool((await session.execute(stmt)).scalar())


async def resolve_private_telegram_link(
    session: AsyncSession, user_id: uuid.UUID
) -> TelegramLink | None:
    """Pick one private link deterministically for the dispatcher."""
    stmt = (
        select(TelegramLink)
        .where(*_private_chat_conditions(user_id))
        .order_by(TelegramLink.created_at.asc(), TelegramLink.id.asc())
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def load_user_preferences(
    session: AsyncSession, user: User
) -> ChannelPreferences:
    """Resolve a linked account's channel policy."""
    return ChannelPreferences(
        has_user=True,
        telegram=bool(user.notify_telegram),
        email=bool(user.notify_email),
        telegram_linked=await has_private_telegram_link(session, user.id),
        email_address=user.email,
    )


async def load_member_preferences(
    session: AsyncSession, member_id: uuid.UUID
) -> ChannelPreferences:
    """Resolve a tenant member's channel policy.

    A ghost row (``user_id IS NULL``) has no account-level identity, so it can
    only receive the in-app row. Returning a preference object rather than
    raising keeps the outbox path total: a missing account is a valid state,
    not an error.
    """
    member = await session.get(TenantMember, member_id)
    if member is None or member.user_id is None:
        return ChannelPreferences(
            has_user=False,
            telegram=False,
            email=False,
            telegram_linked=False,
            email_address=None,
        )
    user = await session.get(User, member.user_id)
    if user is None:
        return ChannelPreferences(
            has_user=False,
            telegram=False,
            email=False,
            telegram_linked=False,
            email_address=None,
        )
    return await load_user_preferences(session, user)


def effective_channels(
    requested: tuple[str, ...], preferences: ChannelPreferences
) -> tuple[str, ...]:
    """The channel entries a notification row should carry.

    In-app is mandatory for a real recipient. External channels are included
    only when the producer asked for them, the user kept them enabled, and the
    transport can actually reach the account. A ghost recipient therefore gets
    exactly one entry instead of two channels that would retry and dead-letter.
    """
    if not preferences.has_user:
        return ("in_app",)

    requested_set = set(requested)
    channels = ["in_app"]
    if (
        "telegram" in requested_set
        and preferences.telegram
        and preferences.telegram_available
    ):
        channels.append("telegram")
    if "email" in requested_set and preferences.email and preferences.email_available:
        channels.append("email")
    return tuple(channels)


def preference_allows(preferences: ChannelPreferences, channel: str) -> bool:
    """Whether the user's *current* preference permits an external channel."""
    if channel == "telegram":
        return preferences.telegram
    if channel == "email":
        return preferences.email
    return True


def preference_state(preferences: ChannelPreferences) -> dict[str, bool]:
    """The read-side availability flags the profile UI renders."""
    return {
        "in_app": True,
        "telegram": preferences.telegram,
        "email": preferences.email,
        "telegram_linked": preferences.telegram_linked,
        "telegram_available": preferences.telegram_available,
        "email_available": preferences.email_available,
    }
