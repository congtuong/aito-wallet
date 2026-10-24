"""Formatters that render backend `events` rows for Telegram messages.

Backend owns the schema; agents queries the same Postgres instance to render
read-only cards. The formatters are pure functions over model rows + a
resolved `WEB_APP_BASE_URL`, so they're trivial to unit-test without
touching the DB.

Conventions:
  - HTML parse mode (same as manual_commands.py).
  - One event per message — Telegram's 4096-char limit is comfortable here.
  - "Mở trong CourtPay" button always points at `/events/{event_id}` on the
    web app so users land on the same event detail view.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from courtpay_agents.config import settings
from courtpay_agents.models.event import Event

# Vietnam timezone for "Sun 18:00" style displays.
_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

_STATUS_EMOJI = {
    "open": "🟢",
    "voting_closed": "🟡",
    "converted": "✅",
    "cancelled": "⚫",
}


def _format_dt(value: datetime | None) -> str:
    """Render an aware datetime as `Sun 18:00 30/09` in VN tz.

    None → "—".
    """
    if value is None:
        return "—"
    # Convert UTC → VN for display only (data stays UTC in DB).
    local = value.astimezone(_VN_TZ)
    return local.strftime("%a %H:%M %d/%m")


def _status_chip(status: str) -> str:
    return _STATUS_EMOJI.get(status, "❔") + f" <i>{status}</i>"


def event_detail_url(event_id: uuid.UUID, tenant_id: uuid.UUID | None = None) -> str:
    """Deep-link to the web app's event detail page.

    Includes tenantId so the route resolves — the canonical public event
    surface lives at `/t/{tenantId}/share/events/{id}`. share_token bootstrap
    happens client-side via localStorage; Telegram deep-link doesn't carry it.
    """
    base = settings.WEB_APP_BASE_URL.rstrip("/")
    if tenant_id is not None:
        return f"{base}/t/{tenant_id}/share/events/{event_id}"
    return f"{base}/events/{event_id}"


def event_open_button(event_id: uuid.UUID, tenant_id: uuid.UUID | None = None) -> InlineKeyboardMarkup:
    """Single inline button: 'Mở trong CourtPay' → /t/{tenantId}/share/events/{id}."""
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("Mở trong CourtPay 🌐", url=event_detail_url(event_id, tenant_id))]]
    )


def _stripped(value: str | None) -> str:
    """Trimmed text of a nullable column ('' when missing)."""
    return (value or "").strip()


def _stripped_or(value: str | None, default: str) -> str:
    """Trimmed text of a nullable column, falling back to `default`."""
    return _stripped(value) or default


def format_event_card(event: Event, *, vote_count: int = 0) -> str:
    """Render one event as an HTML card. Vote count optional."""
    title = _stripped_or(event.title, "(không có tiêu đề)")
    when = _format_dt(event.start_time)
    end = _format_dt(event.end_time)
    location = _stripped_or(event.location, "—")
    description = _stripped(event.description)
    desc_block = f"\n📝 <i>{description}</i>" if description else ""
    votes_block = f"\n👥 Votes: <b>{vote_count}</b>" if vote_count else ""

    return (
        f"<b>{title}</b>\n"
        f"🆔 <code>{event.id}</code>\n"
        f"🕒 {when} → {end}\n"
        f"📍 {location}\n"
        f"📌 {_status_chip(event.status)}"
        f"{desc_block}"
        f"{votes_block}"
    )


def format_event_list(events: list[Event]) -> str:
    """Render up to 10 events as a compact bulleted list."""
    if not events:
        return "📭 Chưa có event nào."
    head = f"📅 <b>{len(events)} event gần nhất</b>\n\n"
    rows = []
    for idx, e in enumerate(events, 1):
        title = (e.title or "").strip() or "(không có tiêu đề)"
        when = _format_dt(e.start_time)
        rows.append(
            f"{idx}. <b>{title}</b> — {when} "
            f"<code>{str(e.id)[:8]}</code>"
        )
    return head + "\n".join(rows)
