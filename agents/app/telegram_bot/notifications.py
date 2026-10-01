"""Push event updates to Telegram — multi-group fan-out + DM fallback.

Triggered by the data-mutation call site (LLM agent → MCP tool call):
after `create_event` / `event_vote` / `event_close_voting` /
`event_convert` / `cancel_event` succeed, the caller fires this with
`asyncio.create_task(notify_event_attendees(event_id, kind))`.

Delivery strategy (plan Trade-off 3):
  1. Fan out to ALL linked groups for the tenant.
  2. For each DM-bound member (linked Telegram user), batch-check
     membership in every linked group via `asyncio.gather`.
  3. Skip DM if member is in ANY group.
  4. Members in 0 groups → DM only.
  5. Failures are logged at warning; never propagated.

This is best-effort, fire-and-forget. The bot's polling loop must
keep running even if Telegram returns 429/403.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Iterable

from sqlalchemy import select
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatMemberStatus
from telegram.ext import Application

from app.config import settings
from app.database import get_db
from app.models.event import Event
from app.models.telegram_link import TelegramLink
from app.models.tenant_telegram_group import TenantTelegramGroup

logger = logging.getLogger(__name__)


# ─────────────────────────── templates ───────────────────────────


_KIND_TEMPLATES = {
    "created": "🆕 Event mới: <b>{title}</b>\n🕐 {when}\n📍 {location}",
    "vote": "🗳 Cập nhật vote cho <b>{title}</b>\nYes {yes} · No {no} · Maybe {maybe}",
    "closed": "🔒 Voting đã đóng cho <b>{title}</b>",
    "cancelled": "❌ Event <b>{title}</b> đã bị hủy",
    "converted": "💸 Event <b>{title}</b> đã chuyển thành expense",
}


def _event_url(event_id: uuid.UUID) -> str:
    base = settings.WEB_APP_BASE_URL.rstrip("/")
    return f"{base}/events/{event_id}"


def _build_text(event: Event, kind: str, votes: dict | None) -> str:
    template = _KIND_TEMPLATES.get(kind)
    if template is None:
        raise ValueError(f"Unknown notification kind: {kind}")
    v = votes or {}
    when = (
        event.start_time.strftime("%a %H:%M %d/%m")
        if event.start_time is not None
        else "(chưa có giờ)"
    )
    return template.format(
        title=event.title or "(không có tiêu đề)",
        when=when,
        location=event.location or "(chưa có địa điểm)",
        yes=v.get("yes", 0),
        no=v.get("no", 0),
        maybe=v.get("maybe", 0),
    )


def _build_markup(event_id: uuid.UUID, tenant_id: uuid.UUID | None = None) -> InlineKeyboardMarkup:
    base = settings.WEB_APP_BASE_URL.rstrip("/")
    if tenant_id is not None:
        url = f"{base}/t/{tenant_id}/share/events/{event_id}"
    else:
        url = f"{base}/events/{event_id}"
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("Mở trong CourtPay ↗", url=url)]]
    )


# ─────────────────────────── helpers ───────────────────────────


def _get_application() -> Application | None:
    from app.telegram_bot.bot import get_telegram_application

    return get_telegram_application()


async def _send_one(app: Application, chat_id: str | int, text: str, markup) -> None:
    try:
        await app.bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode="HTML",
            reply_markup=markup,
        )
    except Exception as exc:
        logger.warning(
            "telegram send_message failed for chat %s: %s",
            chat_id,
            exc,
        )


async def _is_member_in_any_group(
    app: Application,
    *,
    telegram_user_id: str,
    group_chat_ids: Iterable[str],
) -> bool:
    """Return True if the telegram user is present in ANY of the given groups."""
    for group_chat_id in group_chat_ids:
        try:
            member = await app.bot.get_chat_member(
                chat_id=group_chat_id,
                user_id=int(telegram_user_id),
            )
        except Exception as exc:
            logger.warning(
                "getChatMember failed for user %s in %s: %s",
                telegram_user_id,
                group_chat_id,
                exc,
            )
            # Treat API failure as "not in group" so we don't lose the DM.
            continue
        if member is None or member.status in (
            ChatMemberStatus.LEFT,
            ChatMemberStatus.BANNED,
        ):
            continue
        return True
    return False


# ─────────────────────────── entry point ───────────────────────────


async def notify_event_attendees(
    event_id: uuid.UUID,
    kind: str,
    votes: dict | None = None,
) -> None:
    """Fan out an event update. Best-effort; never raises.

    Caller pattern:
        asyncio.create_task(
            notify_event_attendees(event.id, "created")
        )
    """
    try:
        app = _get_application()
        if app is None:
            logger.info(
                "notify_event_attendees skipped (no bot app) for event %s",
                event_id,
            )
            return

        async for db in get_db():
            event = await db.get(Event, event_id)
            if event is None:
                logger.warning(
                    "notify_event_attendees: event %s not found", event_id
                )
                return

            dm_links = list(
                (
                    await db.execute(
                        select(TelegramLink).where(
                            TelegramLink.active_tenant_id == event.tenant_id
                        )
                    )
                )
                .scalars()
                .all()
            )

            groups = list(
                (
                    await db.execute(
                        select(TenantTelegramGroup).where(
                            TenantTelegramGroup.tenant_id == event.tenant_id
                        )
                    )
                )
                .scalars()
                .all()
            )
            break
    except Exception as exc:
        logger.warning(
            "notify_event_attendees: DB phase failed for %s: %s",
            event_id,
            exc,
        )
        return

    if not dm_links and not groups:
        return

    text = _build_text(event, kind, votes)
    markup = _build_markup(event.id, event.tenant_id)

    # Phase 1: fan out to ALL groups for the tenant.
    for group in groups:
        await _send_one(app, group.telegram_chat_id, text, markup)

    # Phase 2: DM fallback — only when there are groups to check against.
    dm_targets: list[TelegramLink] = dm_links
    if groups and dm_links:
        group_chat_ids = [g.telegram_chat_id for g in groups]

        async def check(link: TelegramLink) -> TelegramLink | None:
            in_any = await _is_member_in_any_group(
                app,
                telegram_user_id=link.telegram_user_id,
                group_chat_ids=group_chat_ids,
            )
            return None if in_any else link

        gathered = await asyncio.gather(
            *(check(link) for link in dm_links),
            return_exceptions=False,
        )
        dm_targets = [r for r in gathered if r is not None]

    # Phase 3: send to remaining DM targets with a small throttle.
    for link in dm_targets:
        await _send_one(app, link.telegram_chat_id, text, markup)
        await asyncio.sleep(0.05)


# ─────────────────────────── convenience wrappers ───────────────────────────


async def notify_event_created(event_id: uuid.UUID) -> None:
    await notify_event_attendees(event_id, "created")


async def notify_event_voted(event_id: uuid.UUID, votes: dict) -> None:
    await notify_event_attendees(event_id, "vote", votes=votes)


async def notify_event_closed(event_id: uuid.UUID) -> None:
    await notify_event_attendees(event_id, "closed")


async def notify_event_cancelled(event_id: uuid.UUID) -> None:
    await notify_event_attendees(event_id, "cancelled")


async def notify_event_converted(event_id: uuid.UUID) -> None:
    await notify_event_attendees(event_id, "converted")