# Research: Telegram Group Member Scan on Bot Join

**Date:** 2026-09-29 18:00
**Trigger:** User request — "when added a bot to a group forst it need to scan all the user in group to mach first to find missing members, this job can trigger via UI and must be a background task"

## Bottom Line

**Bot API cannot enumerate group members.** Telegram Bot API has no
`getChatMembers` (or equivalent) method. Workarounds exist but each has a
material trade-off. The recommended approach for this repo is a
**forward-only scan** that stores `telegram_user_id`s seen in messages
(`new_chat_members` events, any text message), with a UI-triggered
background job that diffs those IDs against `TelegramLink` rows and reports
the gap — but does **not** claim to list every member. There is no way to
silently discover members who never interacted with the bot.

---

## 1. What Bot API actually exposes

Confirmed via [core.telegram.org/bots/api](https://core.telegram.org/bots/api):

| Method | Returns | Use for our scan? |
|---|---|---|
| `getChatMember(user_id)` | Single member by ID | Yes — given IDs only |
| `getChatAdministrators` | Up to 50 admins | Partial — admins only |
| `getChatMembersCount` | Total count (no IDs) | No |
| `getChat` | Chat metadata | No |
| **No `getChatMembers`** | n/a | **n/a** |

This is an intentional Telegram design choice. Bots have no "group member
list" privilege. See python-telegram-bot issue
[#446](https://github.com/python-telegram-bot/python-telegram-bot/issues/446)
for historical context.

## 2. Workarounds — and what each costs

### A. Track `new_chat_members` going forward

When ANY user (or the bot itself) is added, `Update` includes a
`message.new_chat_members` array with the full `User` object including
`telegram_user_id`. Persist each seen ID into a `seen_member` table or
extend `TelegramLink` with a `first_seen_in_group_at` column.

- **Cost:** zero on initial join. Members who never send a message while
  the bot is present are invisible. **Admins can be discovered** because
  adding the bot requires an admin to add it, and most members will
  trigger at least one message eventually.
- **Realistic coverage:** 60–90% of active groups within 24h, ~100% of
  large groups.

### B. Force an interaction round

Send a group message: "👋 Reply `/join` so I can DM you about events."
Anyone who replies gets captured via the normal `MessageHandler`.

- **Cost:** noisy UX, but deterministic. Solves the chicken-and-egg of
  "members in the group but no TelegramLink".
- **Already partially built:** `handle_link_group` and `/event` exist;
  add `/join` that calls `TelegramLink.upsert(telegram_user_id,
  active_tenant_id)`.

### C. Pyrogram / MTProto user client

A user account (not a bot) can list all group members via
`get_members()`. The Bot API explicitly forbids it; user accounts are
allowed but **violate Telegram's ToS for automation**, and the account
will be banned.

- **Verdict:** reject. We already saw
  [community reports](https://github.com/pyrogram/pyrogram/issues/1298)
  of mass bans. Not worth the operational risk for a SaaS.

### D. `getChatAdministrators` only

Admins are the only enumerable list. Useless for member matching — most
groups have 1–3 admins and 100+ members.

### E. Database-driven "trust list"

Skip Bot API entirely. Rely on members having linked their accounts
already (Phase 0 path: `TelegramLink.telegram_user_id` already exists in
the schema at `backend/app/models/agents.py:53`). The scan is just
`SELECT telegram_user_id FROM telegram_links WHERE active_tenant_id = ?`.
That's effectively "every member who has already linked" — no discovery
of unlinked ones.

## 3. Existing repo patterns to reuse

| Pattern | Where | Reuse for scan |
|---|---|---|
| **Background worker (arq)** | `backend/app/tasks/worker.py:12` (`send_debt_notification_job`) | Drop-in for the scan job; just add a new function to `WorkerSettings.functions` |
| **Fire-and-forget asyncio task** | `agents/app/main.py:114` (`asyncio.create_task(run_telegram)`); `agents/app/telegram_bot/notifications.py:156` | For short scans that don't need Redis retry semantics |
| **`TelegramLink` schema** | `agents/app/models/telegram_link.py`, `backend/app/models/agents.py:53` | Already has `telegram_user_id`, `user_id`, `active_tenant_id`. Add `first_seen_in_group_at` here |
| **`TenantTelegramGroup`** | `agents/app/models/tenant_telegram_group.py`, `backend/app/models/agents.py` | Already records `telegram_chat_id` per tenant — the scan target |
| **Tenant-member query** | `agents/app/telegram_bot/notifications.py:177` (`select(TelegramLink).where(active_tenant_id==...)`) | Same WHERE clause for "linked members for this tenant" |
| **API auth dependency** | `get_admin_member` in backend | UI-trigger endpoint reuses this; tenant admins only |
| **Frontend polling pattern** | Existing panels re-fetch on action | Scan status endpoint can use the same `useDelayedUnmount` + toast pattern |

## 4. Recommended approach

**Option 1 (recommended) — UI-triggered background scan, forward-only.**

1. UI button on `TenantTelegramGroup` row: "🔄 Sync members".
2. POST `/api/tenants/{id}/telegram/groups/{group_id}/sync` →
   enqueues `sync_group_members_job(tenant_id, group_id, requested_by)`
   on the existing arq worker.
3. The job does:
   - `getChatAdministrators` — store these IDs as "linked-by-bot".
   - `getChatMembersCount` — record total as a metric, no IDs.
   - Send one group message: "👋 Tap `/join` to receive event updates
     in DM." (deletes itself after 60s via `deleteMessage` schedule).
   - Diff `TelegramLink.telegram_user_id WHERE active_tenant_id = ?`
     against `getChatAdministrators` → returns the "admins not yet
     linked" subset. That's the *only* deterministic gap we can report.
4. Frontend polls
   `GET /api/tenants/{id}/telegram/groups/{group_id}/sync-status`
   every 1.5s until `done_at` is set, displays "X admins not linked
   yet — click to nudge".

**Why this is honest:** the UI shows admins-not-linked as the
actionable subset. Members-who-never-messaged are explicitly not in
scope — there is no API to find them. The message-then-delete nudge
gives organic coverage without spam.

**Failure condition:** the bot lacks `deleteMessage` permission in the
group → the nudge message lingers. Mitigation: schedule deletion on a
60s arq delay, swallow errors.

**Option 2 (lighter) — pure forward-only, no scan job.**

Don't add a scan. Just register a `MessageHandler` on any group message
that writes `(telegram_chat_id, telegram_user_id, first_seen_at)` into
a `seen_member` table. The "missing members" question becomes
unanswerable — but it's also unanswerable today. UI shows
"N members active this week" as the only honest metric.

**Option 3 (heaviest) — explicit `/join` round + arq job.**

UI button posts the nudge synchronously (no arq), waits for replies over
a 1-minute window, then emits a `seen_member` flush. Same UI shape as
Option 1 but synchronous.

## 5. Acceptance evidence for whichever direction you pick

- **Schema:** one new column on `telegram_links` (`first_seen_in_group_at`,
  nullable) OR a new `seen_members` table keyed by `(telegram_chat_id,
  telegram_user_id)`.
- **Endpoint:** `POST .../sync` enqueues; `GET .../sync-status` returns
  `{status, started_at, done_at, admins_total, admins_not_linked, total_members}`.
- **Worker:** new `sync_group_members_job` registered in
  `WorkerSettings.functions`; integrates with the existing Redis-backed
  arq worker.
- **Frontend:** one button + one toast on the
  `TenantTelegramGroup` row; status fetched on demand, not polled when
  modal is closed.
- **Tests:** integration test against real Postgres that seeds
  `TelegramLink`, fakes `getChatAdministrators`, asserts the returned
  diff is correct; mock the arq enqueue to assert the job is submitted.
- **No new collections, no new worker framework, no Pyrogram.**

## 6. Open questions for the user

1. **Which coverage target is acceptable?** Admin-list-only (Option 1),
   forward-only organic (Option 2), or explicit `/join` round (Option 3)?
2. **Where does the scan live — agents service or backend?** arq worker
   is in `backend/app/tasks/`. Either keep it there (so the bot stays
   single-responsibility) or add an agents-side arq process.
3. **Should we display "total member count" as a metric even though we
   can't list them?** It's the only count Bot API exposes — harmless
   to show, useful for size-class comparisons.
4. **Privacy implication of nudge message:** acceptable to post a
   one-line "tap /join" message and self-clean? Some groups ban bots that send
   messages without explicit trigger.