---
title: Telegram Event Support
date: 2026-09-29
slug: telegram-event-support
status: draft
owner: agents/app/telegram_bot/
---

# Telegram Event Support

## Context

LLM agent does events through chat — `module-event` skill wired, 7 MCP tools (`list_events`, `create_event`, `event_vote`, `event_close_voting`, `event_convert`, `cancel_event`, `get_or_create_share_token`) sit behind natural-language path. Telegram lacks direct event surface:

- No quick `/event` to see next match.
- No push when event created / vote shifts / voting closes / event cancelled.
- Members who never open chat miss updates entirely.

Inline voting in Telegram (callback_query + yes/no buttons) was the original plan. Dropped: requires tight Telegram UI code, ghost-user sign-up flow, vote-callback wiring. Future maintainer job.

New addition: **tenant ↔ telegram group linkage**. Today notifications go only to individual DMs (resolved via `telegram_links.user_id`). With a tenant-linked group, all members see updates in one place. Better UX, single "right chat" for the agent.

Current goal: Telegram sends a deep-link to the app. Web app handles read + vote (existing infra). Group-linked notifications: prefer group chat, DM fallback for non-group members. Ghost user flow deferred.

## Outcome

1. `/event`, `/events`, `/events_week` — text reply with deep-link button "Mở trong CourtPay" → app event page. No vote buttons.
2. Tenant ↔ group linkage — multi-group per tenant. Admin generates one-time token in web settings, runs `/link_group <token>` in group. Bot validates token + admin role, persists `(tenant_id, telegram_chat_id)` mapping. Same group can only link to one tenant (no cross-tenant squatting).
3. Push notification — when event created / voted / closed / cancelled / converted:
   - Send to ALL linked groups for the tenant (fan-out).
   - For each DM link, check if member is in ANY of the tenant's linked groups via `getChatMember` (batched via `asyncio.gather`). Skip DM if in any group.
   - Members in 0 groups → DM only.
4. Deep-link works for: linked members (open app, already authed), unlinked ghost users (open app, sign-in).
5. Ghost user sign-up via deep-link — deferred, future maintainer. Current scope: link works for linked members only. Unlinked click → app sign-in page (existing flow), no auto-sign-up.

## Constraints

- **New schema** — 2 tables:
  - `tenant_telegram_groups (id, tenant_id, telegram_chat_id, telegram_chat_title, linked_by_user_id, linked_at)` — multi-group per tenant. `UNIQUE(tenant_id, telegram_chat_id)` (one tenant cannot link same chat twice; cross-tenant same-chat allowed at DB level but enforced as one-tenant-per-chat by app).
  - `tenant_group_link_tokens (id, tenant_id, token, created_by_user_id, created_at, expires_at, used_at)` — single-use, 10-min expiry.
- **No new MCP tools** — reuse existing 7 event tools via the same `_resolve_tenant_id` / DB session pattern from `telegram_bot/manual_commands.py`.
- **Deep-link URL** — env var `WEB_APP_BASE_URL` (e.g. `https://app.courtpay.com`). Path: `/events/{event_id}`. Query params: none (app reads tenant_id from session).
- **Group admin check** — bot must verify caller is `creator` or `administrator` via `context.bot.get_chat_member(chat_id, user.id)` before persisting link.
- **Token generation** — web admin endpoint `POST /api/tenants/{tenant_id}/telegram/group-link-token` returns `{token, expires_at}`. Owner/admin role only. Token: `secrets.token_urlsafe(24)`.
- **Multi-group fan-out** — notification sends to ALL groups for the tenant. No per-event group picker (admin uses unlink to silence a group).
- **Membership check batching** — for each DM candidate, check `getChatMember` against ALL linked groups via `asyncio.gather`. Skip DM if member in ANY group.
- **Best-effort push** — fire-and-forget. Failures logged at warning, never block originating action.
- **Rate limits** — Telegram ~30 msg/sec. Sleep 50ms between sends for tenants >50 attendees. `getChatMember` calls in parallel (asyncio.gather) to bound latency.
- **Multi-tenant** — active tenant from `telegram_links.active_tenant_id`. `/switch` works as today.
- **Group chats** — read commands work in groups. Notification goes to all linked groups + DM fallback.
- **DB backup** — backup before alembic migration (per house rule).

## Non-goals

- Inline voting in Telegram (callback_query + yes/no buttons) — future maintainer.
- Ghost user sign-up via deep-link (auto-create member from Telegram identity) — future maintainer.
- `/create_event` wizard (multi-step ConversationHandler) — tight Telegram code, defer.
- Event editing via Telegram — covered by LLM "amend" rules (cancel + recreate).
- Event reminders (cron "starts in 1h") — separate task.
- Notification preferences (per-member opt-out) — schema change, defer.
- Telegram native polls (`sendPoll`) — defer.
- Multi-language UI strings — Vietnamese only.

## Trade-offs

### Trade-off 1 — Read path: skip-LLM vs route-through-agent

| | A) Direct DB read | B) Always through LLM |
|---|---|---|
| Latency | ~50ms (1 SELECT) | ~2-5s (LLM round-trip) |
| Determinism | exact format | prompt-dependent |
| Cost | free | $0.001-0.01 / call |
| Skill transfer | none | uses module-event skill |

**Approach chosen**: A) Direct DB read for `/event`, `/events`, `/events_week`. Reasoning: read commands deterministic, LLM adds latency + cost without value. Re-use SQLAlchemy models from `mcp/app/models/event.py` + `_resolve_member` from `event_tools.py`.

**Failure condition**: user asks planning question via `/event` ("when's our next doubles match?"). Mitigation: `/event` always returns next single event + hint "Hỏi chi tiết: chat với tôi." Direct complex queries to free-form chat.

### Trade-off 2 — Notification link button: deep-link to app vs Telegram-side voting

| | A) Deep-link to web app | B) Inline vote buttons |
|---|---|---|
| Code complexity | low (one URL button) | high (callback_query, ghost user, race handling) |
| Vote identity | web session (member_id) | Telegram user_id only — needs courtpay mapping |
| Ghost user | needs future sign-up flow | would need full handler now |
| Cross-device | yes (open in phone browser) | no (Telegram-locked) |
| Vote changes | re-tap button (web UI) | re-tap callback (Telegram) |

**Approach chosen**: A) Deep-link. Reasoning: voting in web app already works, ghost user flow becomes future maintainer's clean isolated task instead of tangled Telegram handler now.

**Failure condition**: ghost user clicks link → app sign-in page → drops off. Mitigation: not current scope; future maintainer adds ghost user auto-sign-up via Telegram `LoginUrl` widget.

### Trade-off 3 — Multi-group delivery model: fan-out to all, smart DM fallback

Multi-group adds cost. For each event notification:
- Groups: G sends (one per linked group).
- Members: M members × G groups `getChatMember` calls (batched via `asyncio.gather`).
- DMs: variable (those not in any group).

| | A) Fan-out groups + DM everyone | B) Fan-out groups + DM-only-if-no-group | C) Fan-out groups + no DM (group-only) |
|---|---|---|---|
| Non-group members | get DM + groups | get DM + groups | miss updates |
| Group-only members | DM + groups (duplicate) | groups only | groups only |
| `getChatMember` cost | 0 | M × G | 0 |
| Code complexity | low | medium (gather batch) | low |
| Latency for 5 groups × 50 members | ~250 sends, no membership API | ~250 sends + 250 `getChatMember` in parallel | ~250 sends |

**Approach chosen**: B) Fan-out groups + DM-only-if-no-group. Reasoning: best UX (members in groups don't get spammed DMs). `asyncio.gather` keeps `getChatMember` cost bounded — 250 parallel calls finish in ~2s vs 250 sequential ~8s.

**Failure condition**: stale `getChatMember` returns "not in group" for member actually in group → DM sent unnecessarily. Acceptable (one duplicate per member max). Treat `LEFT`/`BANNED`/None as not-in-group.

### Trade-off 4 — Per-event group routing vs always fan-out

| | A) Always fan-out to all linked groups | B) Per-event group picker (LLM asks user which group) |
|---|---|---|
| Noise | all groups get every event | user picks target group |
| Implementation | 1 query, N sends | UI flow + DB column `event.target_group_id` |
| UX | simple, predictable | precise but more clicks |

**Approach chosen**: A) Always fan-out. Reasoning: admin who doesn't want noise in a group can unlink it. Per-event picker adds schema + UI complexity not justified by current use case.

**Failure condition**: tenant has 2 groups, only one is for "competitive" events but bot posts casual events there too. Mitigation: admin unlinks the noisy group; or future maintainer adds per-event picker.

### Trade-off 5 — Group link auth: token vs tenant_code

| | A) `/link_group <tenant_code>` | B) `/link_group <one-time token>` |
|---|---|---|
| Audit trail | none (anyone with admin runs it) | server logs who generated token, who consumed it |
| Secret lifetime | persistent (in chat history forever) | 10 min, single-use |
| Phishable | yes (screenshot leaks code) | no (token expires fast) |
| Multi-step | one | two (web → Telegram) |
| Mis-link risk | admin of wrong tenant can link | impossible (token bound to tenant at creation) |

**Approach chosen**: B) Token. Reasoning: audit + short-lived + tenant-bound at creation. Two-step UX acceptable; security wins. Bot still verifies group admin via `getChatMember` before persisting.

**Failure condition**: admin generates token, gets distracted, leaves → token expires in 10 min. Mitigation: token TTL shown in UI ("Hết hạn lúc 14:35").

## Files

### Modify

| File | Change |
|---|---|
| `agents/app/telegram_bot/handlers.py` | Add `/event`, `/events`, `/events_week`, `/link_group` command handlers. No callback_query vote branches. |
| `agents/app/telegram_bot/bot.py` | Register the 4 new command handlers. |
| `agents/app/telegram_bot/config.py` (or settings) | Add `WEB_APP_BASE_URL` env var. |
| `agents/app/agent/skills/module-event/SKILL.md` | Add note: `/event`, `/events` preferred for read paths. |
| Backend `tenants` router | Add `POST /api/tenants/{tenant_id}/telegram/group-link-token` (owner/admin role check). |
| Alembic migration | New: `tenant_telegram_groups` + `tenant_group_link_tokens` tables. |

### Create

| File | Purpose |
|---|---|
| `agents/app/telegram_bot/event_views.py` | `format_event_card(event, votes) -> (text, reply_markup)` — text + URL button. `format_event_list(events, period_label) -> str` — text only. |
| `agents/app/telegram_bot/group_link.py` | `handle_link_group(update, context)` — validate token, verify group admin via `getChatMember`, append `(tenant_id, chat_id)` row. |
| `agents/app/telegram_bot/notifications.py` | `notify_event_attendees(event_id, kind, votes=...)` — multi-group fan-out + DM fallback with batched `getChatMember` via `asyncio.gather`. |
| `agents/app/models/tenant_telegram_group.py` | SQLAlchemy model: `TenantTelegramGroup` (multi-row per tenant, `UNIQUE(tenant_id, telegram_chat_id)`). |
| `agents/app/models/tenant_group_link_token.py` | SQLAlchemy model: `TenantGroupLinkToken`. |
| `backend/app/routers/telegram_group.py` (or add to tenants.py) | `POST /tenants/{id}/telegram/group-link-token` endpoint. |
| `agents/tests/test_telegram_event_views.py` | Unit tests for formatters. |
| `agents/tests/test_telegram_group_link.py` | Token validation, admin check, multi-group append, cross-tenant squat prevention. |
| `agents/tests/test_telegram_event_notifications.py` | Multi-group fan-out + DM fallback (mock `getChatMember`, `send_message`, verify gather batching). |

### Reuse (no change)

| File | What we reuse |
|---|---|
| `mcp/app/tools/event_tools.py` | `list_events`, `event_vote`, etc. |
| `mcp/app/models/event.py` | `Event`, `EventVote`, `EventStatus`. |
| `agents/app/telegram_bot/auth.py` | `get_linked_member`, `link.telegram_chat_id`. |
| `agents/app/database.py` | `get_db` async session generator. |
| Frontend `/events/[id]` page | Existing event detail page with vote UI. Deep-link opens here. |

## Implementation Sketch

### `agents/app/telegram_bot/event_views.py`

```python
"""Pure formatters for Telegram event cards and lists — no I/O, easy to test."""
from datetime import datetime
from html import escape

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from mcp.app.models.event import Event, EventStatus
from app.config import settings

EVENT_EMOJI = {"open": "🗳", "voting_closed": "🔒", "scheduled": "📅",
               "completed": "✅", "cancelled": "❌", "converted": "💸"}


def _event_url(event_id: str) -> str:
    base = settings.WEB_APP_BASE_URL.rstrip("/")
    return f"{base}/events/{event_id}"


def format_event_card(event: Event, votes: dict[str, int]) -> tuple[str, InlineKeyboardMarkup | None]:
    emoji = EVENT_EMOJI.get(event.status.value, "📅")
    when = event.start_time.strftime("%a %d/%m %H:%M")
    venue = event.venue or "(chưa có venue)"
    yes, no, maybe = votes.get("yes", 0), votes.get("no", 0), votes.get("maybe", 0)
    text = (
        f"{emoji} <b>{escape(event.title)}</b>\n"
        f"🕐 {when}\n"
        f"📍 {escape(venue)}\n"
        f"👥 Yes {yes} · No {no} · Maybe {maybe}\n"
        f"Trạng thái: <b>{event.status.value}</b>"
    )
    buttons = [[InlineKeyboardButton("Mở trong CourtPay ↗", url=_event_url(str(event.id)))]]
    return text, InlineKeyboardMarkup(buttons)


def format_event_list(events: list[Event], period_label: str) -> str:
    if not events:
        return f"📭 Không có event nào {period_label}."
    lines = [f"📋 <b>Event {period_label}</b>\n"]
    for e in events:
        emoji = EVENT_EMOJI.get(e.status.value, "📅")
        when = e.start_time.strftime("%a %d/%m %H:%M")
        lines.append(f"{emoji} <b>{escape(e.title)}</b> — {when}")
    return "\n".join(lines)
```

### `agents/app/telegram_bot/notifications.py`

```python
"""Push event updates to Telegram attendees — multi-group fan-out + DM fallback."""
import asyncio
import logging
from uuid import UUID

from sqlalchemy import select
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatMemberStatus

from app.database import get_db
from app.models.telegram_link import TelegramLink
from app.models.tenant_telegram_group import TenantTelegramGroup
from app.config import settings
from mcp.app.models.event import Event, EventVote

logger = logging.getLogger(__name__)


KIND_TEMPLATES = {
    "created":    "🆕 Event mới: <b>{title}</b>\n🕐 {when}\n📍 {venue}",
    "vote":       "🗳 Có cập nhật vote cho <b>{title}</b>\nYes {yes} · No {no} · Maybe {maybe}",
    "closed":     "🔒 Voting đã đóng cho <b>{title}</b>",
    "cancelled":  "❌ Event <b>{title}</b> đã bị hủy",
    "converted":  "💸 Event <b>{title}</b> đã chuyển thành expense",
}


def _event_url(event_id: str) -> str:
    base = settings.WEB_APP_BASE_URL.rstrip("/")
    return f"{base}/events/{event_id}"


async def notify_event_attendees(event_id: UUID, kind: str, votes: dict | None = None) -> None:
    """Fire-and-forget Telegram push — multi-group fan-out + DM fallback.

    1. Resolve event + attendees (voters + creator).
    2. Fetch ALL linked groups for the tenant.
    3. Send notification to each group (fan-out).
    4. For each DM link, batch `getChatMember` against ALL groups via asyncio.gather.
       Skip DM if member is in ANY group; otherwise DM.
    5. Failures (blocked bot, deleted chat, rate limits) logged, never raised.
    """
    try:
        async for db in get_db():
            event = await db.get(Event, event_id)
            if not event:
                return

            voter_ids = await db.execute(
                select(EventVote.member_id).where(EventVote.event_id == event_id).distinct()
            )
            member_ids = {row[0] for row in voter_ids.all()}
            member_ids.add(event.created_by)

            links = await db.execute(
                select(TelegramLink).where(
                    TelegramLink.user_id.in_(member_ids),
                    TelegramLink.active_tenant_id == event.tenant_id,
                )
            )
            dm_links = list(links.scalars().all())

            groups = list((await db.execute(
                select(TenantTelegramGroup).where(TenantTelegramGroup.tenant_id == event.tenant_id)
            )).scalars().all())
            break

        if not dm_links and not groups:
            return

        v = votes or {}
        text = KIND_TEMPLATES[kind].format(
            title=event.title,
            when=event.start_time.strftime("%a %d/%m %H:%M"),
            venue=event.venue or "(chưa có venue)",
            yes=v.get("yes", 0), no=v.get("no", 0), maybe=v.get("maybe", 0),
        )
        buttons = [[InlineKeyboardButton("Mở trong CourtPay ↗", url=_event_url(str(event.id)))]]
        markup = InlineKeyboardMarkup(buttons)

        app = await _get_app()
        if app is None:
            return

        # Fan-out to all groups
        for group in groups:
            try:
                await app.bot.send_message(
                    chat_id=group.telegram_chat_id, text=text, parse_mode="HTML",
                    reply_markup=markup,
                )
            except Exception as exc:
                logger.warning("group notify failed for chat %s: %s", group.telegram_chat_id, exc)

        # DM fallback — batch membership checks via asyncio.gather
        if groups and dm_links:
            dm_targets = await _filter_dm_targets(app, dm_links, groups)
        else:
            dm_targets = dm_links

        for link in dm_targets:
            try:
                await app.bot.send_message(
                    chat_id=link.telegram_chat_id, text=text, parse_mode="HTML",
                    reply_markup=markup,
                )
                await asyncio.sleep(0.05)
            except Exception as exc:
                logger.warning("dm notify failed for chat %s: %s", link.telegram_chat_id, exc)
    except Exception as exc:
        logger.warning("notify_event_attendees failed for event %s: %s", event_id, exc)


async def _filter_dm_targets(app, dm_links, groups) -> list:
    """Return DM links for members NOT in any linked group.

    Batches `getChatMember` calls across (link × group) pairs via asyncio.gather.
    """
    async def check(link):
        for group in groups:
            try:
                member = await app.bot.get_chat_member(
                    chat_id=group.telegram_chat_id, user_id=int(link.telegram_user_id),
                )
                if member.status not in (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED, None):
                    return None  # member is in this group → skip DM
            except Exception as exc:
                logger.warning("getChatMember failed for user %s in group %s: %s",
                               link.telegram_user_id, group.telegram_chat_id, exc)
        return link

    results = await asyncio.gather(*(check(link) for link in dm_links))
    return [r for r in results if r is not None]


async def _get_app():
    from app.telegram_bot.bot import get_telegram_application
    return get_telegram_application()
```

### `agents/app/telegram_bot/group_link.py`

```python
"""/link_group command — validate token, verify admin, persist mapping."""
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from telegram.constants import ChatMemberStatus

from app.database import get_db
from app.models.tenant_telegram_group import TenantTelegramGroup
from app.models.tenant_group_link_token import TenantGroupLinkToken

logger = logging.getLogger(__name__)


async def handle_link_group(update, context) -> None:
    """`/link_group <token>` — link current group chat to the tenant bound to token.

    Multi-group: appends new row if (tenant_id, chat_id) not already linked.
    Same chat_id cannot link to two tenants (DB UNIQUE constraint).
    """
    if not update.effective_chat or update.effective_chat.type == "private":
        await update.message.reply_text("❌ Lệnh này chỉ chạy trong group chat.")
        return

    if not context.args or len(context.args) != 1:
        await update.message.reply_text(
            "Cách dùng:\n"
            "1. Vào CourtPay web → Settings → Telegram Group → Generate token\n"
            "2. Quay lại group này, chạy: <code>/link_group &lt;token&gt;</code>",
            parse_mode="HTML",
        )
        return

    token = context.args[0].strip()
    chat_id = str(update.effective_chat.id)
    user_id = update.effective_user.id

    try:
        # Verify caller is group admin
        member = await context.bot.get_chat_member(chat_id=chat_id, user_id=user_id)
        if member.status not in (ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR):
            await update.message.reply_text("❌ Chỉ group admin mới liên kết được.")
            return

        async for db in get_db():
            token_row = await db.scalar(
                select(TenantGroupLinkToken).where(TenantGroupLinkToken.token == token)
            )
            if token_row is None or token_row.used_at is not None:
                await update.message.reply_text("❌ Token không hợp lệ hoặc đã dùng.")
                break
            if datetime.now(timezone.utc) > token_row.expires_at:
                await update.message.reply_text("❌ Token đã hết hạn. Tạo token mới.")
                break

            # Check chat_id not already linked to a different tenant (DB allows
            # cross-tenant same-chat; app enforces one-tenant-per-chat for clarity).
            squat = await db.scalar(
                select(TenantTelegramGroup).where(
                    TenantTelegramGroup.telegram_chat_id == chat_id,
                    TenantTelegramGroup.tenant_id != token_row.tenant_id,
                )
            )
            if squat is not None:
                await update.message.reply_text(
                    "❌ Group này đã liên kết với tenant khác."
                )
                break

            # Upsert by (tenant_id, chat_id) — re-link refreshes title/timestamp.
            existing = await db.scalar(
                select(TenantTelegramGroup).where(
                    TenantTelegramGroup.tenant_id == token_row.tenant_id,
                    TenantTelegramGroup.telegram_chat_id == chat_id,
                )
            )
            if existing is not None:
                existing.telegram_chat_title = update.effective_chat.title
                existing.linked_at = datetime.now(timezone.utc)
            else:
                db.add(TenantTelegramGroup(
                    tenant_id=token_row.tenant_id,
                    telegram_chat_id=chat_id,
                    telegram_chat_title=update.effective_chat.title,
                    linked_by_user_id=token_row.created_by_user_id,
                ))

            token_row.used_at = datetime.now(timezone.utc)
            await db.commit()
            await update.message.reply_text(
                f"✅ Group <b>{update.effective_chat.title}</b> đã liên kết với tenant.",
                parse_mode="HTML",
            )
            break
    except Exception as exc:
        logger.warning("link_group failed: %s", exc)
        await update.message.reply_text("❌ Lỗi khi liên kết. Thử lại sau.")
```

### `agents/app/telegram_bot/handlers.py` — new command handlers

```python
async def handle_event(update, context) -> None:
    """/event — next scheduled event as a card with deep-link button."""
    from app.database import get_db
    from app.telegram_bot.event_views import format_event_card
    from mcp.app.models.event import Event, EventStatus
    from sqlalchemy import select, func

    async for db in get_db():
        member = await get_linked_member(db, update.effective_user.id)
        if not member:
            await update.message.reply_text("❌ Tài khoản chưa liên kết. /start để liên kết.")
            break
        tenant_id = member["tenant_id"]
        stmt = (
            select(Event)
            .where(
                Event.tenant_id == tenant_id,
                Event.status.in_([
                    EventStatus.OPEN, EventStatus.VOTING_CLOSED, EventStatus.SCHEDULED,
                ]),
            )
            .order_by(Event.start_time.asc())
            .limit(1)
        )
        event = (await db.execute(stmt)).scalar_one_or_none()
        if not event:
            await update.message.reply_text("📭 Không có event sắp tới.")
            break

        yes = await db.scalar(select(func.count()).select_from(EventVote).where(
            EventVote.event_id == event.id, EventVote.vote == "yes"))
        no = await db.scalar(select(func.count()).select_from(EventVote).where(
            EventVote.event_id == event.id, EventVote.vote == "no"))
        maybe = await db.scalar(select(func.count()).select_from(EventVote).where(
            EventVote.event_id == event.id, EventVote.vote == "maybe"))

        text, markup = format_event_card(event, {"yes": yes or 0, "no": no or 0, "maybe": maybe or 0})
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=markup)
        break
```

## Phases

### Phase 0 — Schema + tenant/group link flow

1. Alembic migration: `tenant_telegram_groups` + `tenant_group_link_tokens` tables (DB backup first).
2. SQLAlchemy models.
3. Backend endpoint `POST /api/tenants/{id}/telegram/group-link-token` (owner/admin role, returns `{token, expires_at}`).
4. Frontend Settings page → Telegram Group section → "Generate link token" button → display token + TTL.
5. `group_link.py` handler for `/link_group <token>`: validate token, verify group admin via `getChatMember`, persist mapping.
6. Register `/link_group` in `bot.py`.
7. Unit tests: token expiry, single-use, admin check, mapping upsert.

Done = admin generates token in web, runs `/link_group <token>` in group, group shows "✅ linked" confirmation.

### Phase 1 — Read commands + deep-link button

1. Add `WEB_APP_BASE_URL` to `app/config.py`.
2. Create `event_views.py` with formatters + URL button.
3. Add `/event`, `/events`, `/events_week` commands + handlers (read-only).
4. Register in `bot.py`.
5. Unit tests for formatters.

Done = read commands return text + "Mở trong CourtPay" button → opens `/events/{id}` in app.

### Phase 2 — Group-aware notifications

1. `notifications.py` with group-aware delivery (per Trade-off 3).
2. Wire into: after `create_event`, `event_vote`, `event_close_voting`, `event_convert`, `cancel_event` MCP tool calls return.
3. Fire via `asyncio.create_task` so LLM response not blocked.
4. Unit tests: group send, DM fallback when member not in group, both paths covered.

Done = creating event in web UI → message in tenant's group chat + DM only to non-group members, within 1s.

### Phase 3 — Frontend event page URL handler (verify)

1. Frontend `/events/[id]/page.tsx` exists (verify). If not, ensure deep-link route exists.
2. Unauthed user → existing sign-in redirect (Next.js middleware).
3. No auth code change expected.

Done = clicking Telegram link in signed-in browser opens event detail page with vote buttons.

## Verification

```bash
# Phase 0
docker compose exec db pg_dump -U app -d badminton > backup_pre_group_link.sql
cd backend && alembic upgrade head
uv run pytest tests/test_telegram_group_link.py -v --no-cov

# Phase 1 + 2
cd agents && uv run pytest tests/test_telegram_event_views.py tests/test_telegram_event_notifications.py -v --no-cov
ruff check app/telegram_bot/

# Manual smoke
# 1. Web → Settings → Telegram Group → Generate token → token shown with TTL
# 2. In Telegram group A (bot added): /link_group <token> → "✅ linked"
# 3. Generate new token → /link_group in group B → both groups linked to same tenant
# 4. /event in group DM → returns next event text + URL button
# 5. Tap button → opens /events/<id> in browser, vote UI
# 6. Vote via web UI → notification in BOTH group A + group B within 1s
# 7. Member IN group A only → notification in group A; DM also arrives? Check spec: DM skipped if member in ANY group → no DM
# 8. Member in 0 groups → DM only
# 9. Cross-tenant squat: try to link group A (linked to tenant X) with tenant Y token → rejected
# 10. Token expiry: wait 11 min → /link_group rejects "expired"
# 11. Single-use: same token twice → second attempt rejected "already used"
# 12. Non-admin runs /link_group → rejected "chỉ group admin"
# 13. /events_week lists events grouped by day, each with deep-link button
# 14. Performance: 5 groups × 50 members → notification completes within 5s (gather batching)
```

## Rollback

1. Drop the 4 command registrations from `bot.py`.
2. Delete `event_views.py` + `notifications.py` + `group_link.py`.
3. Alembic downgrade: drop `tenant_telegram_groups` + `tenant_group_link_tokens`.
4. Notifications fire-and-forget — no DB rollback for already-sent chat messages.

## Out-of-scope follow-ups

- **Inline voting in Telegram** — `callback_query` with yes/no/maybe buttons, vote-callback handler, race handling, idempotency. Tight Telegram UI code. Future maintainer.
- **Ghost user sign-up via deep-link** — detect Telegram user_id from `LoginUrl` widget, auto-create CourtPay member tied to Telegram identity, drop them into the event vote page. Future maintainer.
- **`/create_event` wizard** — multi-step `ConversationHandler` (date → time → venue → confirm). Future maintainer.
- **Event reminders** — cron-style "starts in 1h" via `telegram.ext.JobQueue`. Separate task.
- **Per-event group picker** — currently fan-out to all linked groups. Per-event picker needs schema column + UI.
- **Cached membership** — currently `getChatMember` live per notification. Cache membership in DB with TTL for lower latency on large tenants.
- **Inline event editing** — defer to LLM "amend" path (cancel + recreate).
- **Telegram native polls** (`sendPoll`) — defer; anonymous votes don't fit per-member accountability model.
- **Notification preferences** — per-member opt-out (schema change).
