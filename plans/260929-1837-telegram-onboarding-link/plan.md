---
title: Telegram Onboarding Link
date: 2026-09-29 18:37
slug: telegram-onboarding-link
status: draft
supersedes_phase_3_by: plans/260929-1843-onboarding-consolidation
related:
  - plans/260929-1843-onboarding-consolidation
---

# Telegram Onboarding Link

## Context

Bot posts register links + QR codes in linked Telegram groups. Users complete web onboarding through three entry paths (new register, login+click, QR scan) and converge on a "user has tenant membership" state. We need a single last step "Link your Telegram?" that opens a deep-link to the bot and lets the user complete the link in Telegram.

**Most of this already exists.** Investigation found:

- `TelegramLinkToken` model (backend mirror + agents) with `token`, `user_id`, `tenant_id`, `expires_at`
- `POST /api/telegram/link-token` (agents service) mints the token, returns `{token, bot_username}`
- `GET /api/telegram/status` returns `{is_linked, ...}` for polling
- `verify_link_token()` + `link_telegram_account()` helpers in `agents/app/telegram_bot/auth.py`
- `frontend/lib/api.ts:944` already has `telegramApi.getLinkToken()` + `telegramApi.getStatus()`

What's actually missing:

1. **Single-use enforcement** — `TelegramLinkToken` lacks a `used_at` column. The `PasswordResetToken` pattern (with `used_at` + `token_hash` + atomic claim-via-UPDATE) is the model.
2. **`/start <token>` handler** — `handle_start` exists for bare `/start` but doesn't dispatch on `context.args` to consume the link token.
3. **Frontend `LinkTelegramStep` component** — wires existing `telegramApi.getLinkToken()` + `getStatus()` to a step UI shown after onboarding completes.

## Outcome

After this plan + the linked consolidation plan, after any successful onboarding path, user sees a "Link your Telegram?" card with two buttons (Yes / Skip). "Yes" opens `https://t.me/<bot>?start=<token>`; bot `/start <token>` handler consumes the token (single-use, via `used_at`), upserts the link, replies "✅ Linked!". Frontend polls `telegramApi.getStatus()` until linked, then redirects to `/t/{tid}`.

## Constraints

- **Reuse, don't rebuild.** Use `TelegramLinkToken`, `telegramApi.getLinkToken`, `telegramApi.getStatus`, `verify_link_token`, `link_telegram_account`. The only greenfield code is the bot-side dispatch + the `used_at` column + the frontend component.
- **Single-use via `used_at`** mirroring `PasswordResetToken` — atomic claim-via-UPDATE. No separate consumed-JTI table.
- **TTL: 1 hour** (matches existing `create_link_token` at `agents/app/telegram_bot/auth.py:108`).
- **Multi-agent in flight.** Stage explicit file paths only. Don't use `git add -A`. After committing, re-check `git status`.

## Non-goals

- New endpoint, new model, new auth scheme. All exist.
- Cross-tenant `active_tenant_id` selector UI. Latest `/start` wins.
- Mini App / WebApp shortcut. Out of scope.
- Auto-nudge arq job. Admin-only manual trigger.

## Trade-offs

**Trade-off 1 — `used_at` migration vs delete-on-use.**

Two ways to enforce single-use:

- **(a) Add `used_at` column + atomic UPDATE-claim** (mirrors `PasswordResetToken`). Reuse proven pattern. Cleanup: TTL expires or admin sweep.
- **(b) DELETE the row on consume.** No schema change. But loses audit trail ("user X linked at Y").

**Approach chosen**: (a). Same code path as password reset. Frontend can show "already consumed" message.

**Failure condition**: rowcount != 1 from the claim UPDATE → already used or expired → 400 to bot → bot replies "already consumed or expired".

**Recommendation**: add `used_at` to `TelegramLinkToken`.

**Trade-off 2 — Bot `/start` dispatch location.**

Two options:

- **(a) Extend `handle_start`** — single function with `if context.args: dispatch else: original behavior`.
- **(b) New `handle_start_signup`** with regex filter — registered before `handle_start`.

**Approach chosen**: (a). One function, one dispatch. Single source of truth.

**Failure condition**: bare `/start` regression — covered by existing tests for `handle_start`. The new branch is `if context.args` so the bare case is unchanged.

**Recommendation**: extend `handle_start`.

## Files

| Status | Path | Purpose |
|---|---|---|
| Modify | `agents/app/models/telegram_link_token.py` | Add `used_at` column |
| Modify | `backend/app/models/agents.py` | Add `used_at` column to mirror |
| Create | Alembic migration (agents + backend) | `used_at` nullable DateTime |
| Modify | `agents/app/telegram_bot/auth.py` | Update `verify_link_token` to claim atomically (sets `used_at`) |
| Modify | `agents/app/telegram_bot/bot.py` | Extend `handle_start` to dispatch on args |
| Create | `agents/tests/test_handle_start_signup.py` | Bot handler tests (token consume, replay, expired) |
| Create | `frontend/components/onboarding/LinkTelegramStep.tsx` | Uses existing `telegramApi.getLinkToken()` + `getStatus()` |
| Create | `frontend/components/onboarding/__tests__/LinkTelegramStep.test.tsx` | Component tests |

The wizard consolidation (where LinkTelegramStep is mounted) lives in `plans/260929-1843-onboarding-consolidation`. This plan covers the backend/bot hookup + the component itself.

## Phases

- [Phase 1 — Add `used_at` + extend `handle_start`](phase-01-bot-token-consume.md)
- [Phase 2 — Frontend `LinkTelegramStep`](phase-02-frontend-link-step.md)
- [Phase 3 — Tests + smoke](phase-03-tests-smoke.md)

## Verification

```bash
# 1. Agents lint + tests
cd /media/congtuong/D/personal/badminton_management/agents
ruff check app/models/telegram_link_token.py app/telegram_bot/auth.py \
            app/telegram_bot/bot.py tests/test_handle_start_signup.py
uv run pytest tests/test_handle_start_signup.py -v --no-cov -m integration

# 2. Backend migration applies
cd /media/congtuong/D/personal/badminton_management/backend
uv run alembic upgrade head

# 3. Frontend lint + tests
cd /media/congtuong/D/personal/badminton_management/frontend
bun test components/onboarding/__tests__/LinkTelegramStep.test.tsx
bun run typecheck

# 4. Manual smoke:
#    a) Register new user → wizard ends on LinkTelegramStep
#    b) Tap Yes → deep-link opens Telegram → tap Start → bot replies "Linked"
#    c) Return to web → polling resolves → land on /t/{tid}
#    d) Repeat → see "✓ already linked" card
```

## Rollback

1. **Phase 1** — Revert `used_at` column + migration; `verify_link_token` becomes the old version. Existing endpoints keep working.
2. **Phase 2** — Drop `LinkTelegramStep.tsx`. Wizard terminal step falls back to direct `/t/{tid}` push.
3. **Phase 3** — Drop tests.

No data loss. Pure additive changes.
