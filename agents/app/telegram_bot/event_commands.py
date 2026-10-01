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

from app.database import get_db
from app.models.event import Event, EventVote
from app.telegram_bot.auth import get_linked_member
from app.telegram_bot.event_views import (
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


async def handle_event(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """`/event <id>` — show one event card + deep-link button."""
    if not update.message or not update.effective_user:
        return

    if not context.args or len(context.args) != 1:
        await _reply(
            update,
            context,
            "Cách dùng:\n<code>/event &lt;event_id&gt;</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    raw = context.args[0].strip()
    try:
        event_id = uuid.UUID(raw)
    except ValueError:
        await _reply(update, context, "❌ ID không hợp lệ.")
        return

    async for db in get_db():
        info = await _resolve_self(db, update.effective_user.id)
        if not info:
            await _reply(update, context, "❌ Tài khoản chưa liên kết. Dùng /start.")
            break
        if info.get("requires_tenant_switch"):
            await _reply(update, context, "⚠️ Dùng /switch để chọn nhóm trước.")
            break

        tenant_id = uuid.UUID(str(info["tenant_id"]))
        event = await db.get(Event, event_id)
        if event is None or event.tenant_id != tenant_id:
            await _reply(update, context, "❌ Không tìm thấy event trong nhóm này.")
            break

        counts = await _vote_counts(db, [event.id])
        text = format_event_card(event, vote_count=counts.get(event.id, 0))
        await _reply(update, context, text, parse_mode=ParseMode.HTML)
        await _reply(
            update,
            context,
            " ",
            reply_markup=event_open_button(event.id, event.tenant_id),
        )
        break


async def handle_events(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """`/events` — list upcoming open events (max 10)."""
    if not update.message or not update.effective_user:
        return

    async for db in get_db():
        info = await _resolve_self(db, update.effective_user.id)
        if not info:
            await _reply(update, context, "❌ Tài khoản chưa liên kết. Dùng /start.")
            break
        if info.get("requires_tenant_switch"):
            await _reply(update, context, "⚠️ Dùng /switch để chọn nhóm trước.")
            break

        tenant_id = uuid.UUID(str(info["tenant_id"]))
        events = await _fetch_events_for(
            db,
            tenant_id,
            statuses=("open",),
            only_upcoming=True,
        )
        text = format_event_list(events)
        await _reply(update, context, text, parse_mode=ParseMode.HTML)
        # Always show the first event's deep-link button so users have a tap target.
        if events:
            await _reply(
                update,
                context,
                " ",
                reply_markup=event_open_button(events[0].id, events[0].tenant_id),
            )
        break


async def handle_events_week(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """`/events_week` — list events from now → now + 7 days."""
    if not update.message or not update.effective_user:
        return

    now = datetime.now(timezone.utc)
    week_end = now + timedelta(days=7)

    async for db in get_db():
        info = await _resolve_self(db, update.effective_user.id)
        if not info:
            await _reply(update, context, "❌ Tài khoản chưa liên kết. Dùng /start.")
            break
        if info.get("requires_tenant_switch"):
            await _reply(update, context, "⚠️ Dùng /switch để chọn nhóm trước.")
            break

        tenant_id = uuid.UUID(str(info["tenant_id"]))
        events = await _fetch_events_for(
            db,
            tenant_id,
            statuses=("open", "voting_closed"),
            from_dt=now,
            to_dt=week_end,
        )
        text = format_event_list(events) if events else "📭 Tuần này chưa có event nào."
        await _reply(update, context, text, parse_mode=ParseMode.HTML)
        if events:
            await _reply(
                update,
                context,
                " ",
                reply_markup=event_open_button(events[0].id, events[0].tenant_id),
            )
        break


# ─────────────────────────── wiring ───────────────────────────


def register(application) -> None:
    """Wire event read commands to the Telegram dispatcher."""
    from telegram.ext import CommandHandler

    application.add_handler(CommandHandler("event", handle_event))
    application.add_handler(CommandHandler("events", handle_events))
    application.add_handler(CommandHandler("events_week", handle_events_week))