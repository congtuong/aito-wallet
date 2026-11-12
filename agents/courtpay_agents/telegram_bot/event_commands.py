"""`/event` `/events` `/events_week` — read-only views over backend `events`.

Pattern mirrors `manual_commands.py`: queries the shared Postgres instance
directly (no LLM agent, no MCP hop). All commands resolve the caller's
tenant via `get_linked_member` so multi-tenant users get scoped data.

Output: HTML card + "Mở trong CourtPay" deep-link button to `/events/{id}`.

Reuses:
  - `app.database.get_db` (async session factory).
  - `app.telegram_bot.auth.get_linked_member` (tenant + member resolution).
  - `app.telegram_bot.event_views` (HTML formatters + button).
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from courtpay_agents.database import get_db
from courtpay_agents.models.event import Event, EventVote
from courtpay_agents.models.tenant_member import TenantMember
from courtpay_agents.models.tenant_telegram_group import TenantTelegramGroup
from courtpay_agents.telegram_bot.auth import get_linked_member
from courtpay_agents.telegram_bot.event_views import (
    event_open_button,
    format_event_card,
    format_event_list,
)

logger = logging.getLogger(__name__)


# ─────────────────────────── helpers ───────────────────────────


async def _resolve_self(db, telegram_user_id: int) -> dict[str, Any] | None:
    """Mirror manual_commands._resolve_self; keep both signatures aligned."""
    info = await get_linked_member(db, telegram_user_id)
    if not info:
        return None
    if info.get("requires_tenant_switch"):
        return {"requires_tenant_switch": True}
    return info


async def _reply(update: Update, context, text: str, **kwargs) -> None:
    if update.message:
        await update.message.reply_text(text, **kwargs)


def _has_sender(update: Update) -> bool:
    """True when the update carries both a message and a user."""
    return bool(update.message) and bool(update.effective_user)


def _parse_event_command(context) -> tuple[str, uuid.UUID | None]:
    """Parse `/event <id>` args.

    Returns (status, event_id) where status is one of:
      - "usage"  → wrong number of args
      - "invalid"→ args present but not a UUID
      - "ok"     → event_id parsed
    """
    if not context.args or len(context.args) != 1:
        return "usage", None
    raw = context.args[0].strip()
    try:
        return "ok", uuid.UUID(raw)
    except ValueError:
        return "invalid", None


def _is_group_chat(update: Update) -> bool:
    """True when the update came from a group / supergroup / channel."""
    chat = update.effective_chat
    return bool(chat and chat.type in ("group", "supergroup", "channel"))


async def _resolve_group_tenant(db, chat_id) -> uuid.UUID | None:
    """The tenant bound to a Telegram group, if the group is linked."""
    stmt = select(TenantTelegramGroup.tenant_id).where(
        TenantTelegramGroup.telegram_chat_id == str(chat_id)
    )
    return await db.scalar(stmt)


async def _sender_is_member_of(
    db, info: dict[str, Any], tenant_id: uuid.UUID
) -> bool:
    """True when the sender has an active member row in the tenant."""
    link = info.get("link")
    user_id = getattr(link, "user_id", None)
    if user_id is None:
        # No link object (tests / legacy payloads): fall back to the active
        # member row, which is only valid in its own tenant.
        member_id = info.get("id")
        if member_id is None:
            return False
        member = await db.get(TenantMember, uuid.UUID(str(member_id)))
        return bool(member and member.tenant_id == tenant_id)
    stmt = select(TenantMember.id).where(
        TenantMember.user_id == user_id,
        TenantMember.tenant_id == tenant_id,
        TenantMember.archived_at.is_(None),
    )
    return await db.scalar(stmt) is not None


async def _resolve_tenant(db, update: Update) -> uuid.UUID | None:
    """Resolve the tenant the reply must be scoped to.

    In a linked group the chat's bound tenant is authoritative — a member
    whose active tenant is elsewhere must not see (or be shown) the wrong
    group's events. In DMs the caller's active tenant is used.

    Returns None when the caller is not linked, must switch tenant, the group
    is unlinked, or the caller does not belong to the group's tenant.
    """
    info = await _resolve_self(db, update.effective_user.id)
    if not info:
        await _reply(update, None, "❌ Tài khoản chưa liên kết. Dùng /start.")
        return None
    if info.get("requires_tenant_switch"):
        await _reply(update, None, "⚠️ Dùng /switch để chọn nhóm trước.")
        return None

    sender_tenant = uuid.UUID(str(info["tenant_id"]))
    if not _is_group_chat(update):
        return sender_tenant

    bound_tenant = await _resolve_group_tenant(db, update.effective_chat.id)
    if bound_tenant is None:
        await _reply(
            update,
            None,
            "❌ Nhóm này chưa được liên kết với CourtPay. Dùng /link_group.",
        )
        return None
    if not await _sender_is_member_of(db, info, bound_tenant):
        await _reply(
            update,
            None,
            "❌ Bạn không phải thành viên của nhóm này trên CourtPay.",
        )
        return None
    return bound_tenant


async def _reply_events(
    update: Update,
    context,
    events: list[Event],
    *,
    empty_text: str | None = None,
) -> None:
    """Send the event list plus the deep-link button for the first event."""
    if empty_text is None:
        text = format_event_list(events)
    else:
        text = format_event_list(events) if events else empty_text
    await _reply(update, context, text, parse_mode=ParseMode.HTML)
    # Always show the first event's deep-link button so users have a tap target.
    if events:
        await _reply(
            update,
            context,
            " ",
            reply_markup=event_open_button(events[0].id, events[0].tenant_id),
        )


async def _fetch_events_for(
    db,
    tenant_id: uuid.UUID,
    *,
    statuses: tuple[str, ...] | None = None,
    only_upcoming: bool = False,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
    limit: int = 10,
) -> list[Event]:
    stmt = select(Event).where(Event.tenant_id == tenant_id)
    if statuses is not None:
        stmt = stmt.where(Event.status.in_(statuses))
    if only_upcoming:
        stmt = stmt.where(
            Event.start_time.isnot(None),
            Event.start_time >= datetime.now(timezone.utc),
        )
    if from_dt is not None:
        stmt = stmt.where(
            Event.start_time.isnot(None),
            Event.start_time >= from_dt,
        )
    if to_dt is not None:
        stmt = stmt.where(
            Event.start_time.isnot(None),
            Event.start_time < to_dt,
        )
    stmt = stmt.order_by(Event.start_time.asc().nulls_last()).limit(limit)
    return list((await db.execute(stmt)).scalars().all())


async def _vote_counts(db, event_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """Return {event_id: vote_count} for the given IDs in one round-trip."""
    if not event_ids:
        return {}
    stmt = (
        select(EventVote.event_id, func.count(EventVote.id))
        .where(EventVote.event_id.in_(event_ids))
        .group_by(EventVote.event_id)
    )
    rows = (await db.execute(stmt)).all()
    return {row[0]: int(row[1]) for row in rows}


# ─────────────────────────── handlers ───────────────────────────


async def _show_event_card(
    db,
    update: Update,
    context,
    event_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> None:
    """Render one event card + deep-link button, or report it is not visible."""
    event = await db.get(Event, event_id)
    if event is None or event.tenant_id != tenant_id:
        await _reply(update, context, "❌ Không tìm thấy event trong nhóm này.")
        return

    counts = await _vote_counts(db, [event.id])
    text = format_event_card(event, vote_count=counts.get(event.id, 0))
    await _reply(update, context, text, parse_mode=ParseMode.HTML)
    await _reply(
        update,
        context,
        " ",
        reply_markup=event_open_button(event.id, event.tenant_id),
    )


async def _reply_event_usage_error(
    update: Update, context, status: str
) -> bool:
    """Reply to a malformed `/event` invocation; True when it was answered."""
    if status == "usage":
        await _reply(
            update,
            context,
            "Cách dùng:\n<code>/event &lt;event_id&gt;</code>",
            parse_mode=ParseMode.HTML,
        )
        return True
    if status == "invalid":
        await _reply(update, context, "❌ ID không hợp lệ.")
        return True
    return False


async def handle_event(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """`/event <id>` — show one event card + deep-link button."""
    if not _has_sender(update):
        return

    status, event_id = _parse_event_command(context)
    if await _reply_event_usage_error(update, context, status):
        return

    async for db in get_db():
        tenant_id = await _resolve_tenant(db, update)
        if tenant_id is None:
            break

        await _show_event_card(db, update, context, event_id, tenant_id)
        break


async def handle_events(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """`/events` — list upcoming open events (max 10)."""
    if not _has_sender(update):
        return

    async for db in get_db():
        tenant_id = await _resolve_tenant(db, update)
        if tenant_id is None:
            break

        events = await _fetch_events_for(
            db,
            tenant_id,
            statuses=("open",),
            only_upcoming=True,
        )
        await _reply_events(update, context, events)
        break


async def handle_events_week(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """`/events_week` — list events from now → now + 7 days."""
    if not _has_sender(update):
        return

    now = datetime.now(timezone.utc)
    week_end = now + timedelta(days=7)

    async for db in get_db():
        tenant_id = await _resolve_tenant(db, update)
        if tenant_id is None:
            break

        events = await _fetch_events_for(
            db,
            tenant_id,
            statuses=("open", "voting_closed"),
            from_dt=now,
            to_dt=week_end,
        )
        await _reply_events(
            update,
            context,
            events,
            empty_text="📭 Tuần này chưa có event nào.",
        )
        break


# ─────────────────────────── wiring ───────────────────────────


def register(application) -> None:
    """Wire event read commands to the Telegram dispatcher."""
    from telegram.ext import CommandHandler

    application.add_handler(CommandHandler("event", handle_event))
    application.add_handler(CommandHandler("events", handle_events))
    application.add_handler(CommandHandler("events_week", handle_events_week))
