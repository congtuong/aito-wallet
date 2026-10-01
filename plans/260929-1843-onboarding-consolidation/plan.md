---
title: Onboarding Consolidation
date: 2026-09-29 18:43
slug: onboarding-consolidation
status: draft
supersedes: plans/260929-1837-telegram-onboarding-link/phase-03-frontend-link-step.md
related:
  - plans/260929-1702-qr-fast-register
  - plans/260929-1837-telegram-onboarding-link
---

# Onboarding Consolidation

## Context

Three onboarding flows have accumulated tech debt: `/register` (new user, no tenant), `/join` (invite-code → tenant), and `/join/qr` (phone-match claim → tenant). Two of them end at the same state — user has tenant membership — but ship separate step machines, separate step components, and separate i18n. The original `260929-1837-telegram-onboarding-link` plan added a `LinkTelegramStep` insertion point to two of the three flows, which doubles the surface area.

This plan unifies the two "join existing tenant" flows (`/join` and `/join/qr`) into a single wizard at `/onboard`. `/register` stays as-is — it's a different concern (account creation, no tenant yet). `/init` stays — it's tenant creation/listing, not onboarding.

After this plan lands:

- One wizard shell (`/onboard`).
- One step-machine with five generic steps.
- One `LinkTelegramStep` insertion point (terminal step).
- Two redirect-only shells at the old URLs (preserves external links, deprecation path).

## Outcome

Replacing the two old join pages and five `Qr*Step` components with a single wizard. Net file delta:

| | Before | After |
|---|---|---|
| Page shells | 2 (`/join`, `/join/qr`) | 1 (`/onboard`) + 2 redirect stubs |
| Step components | 5 (`Qr*Step`) | 5 generic (`Identity`, `TenantPicker`, `Pin`, `Confirm`, `Email`) + 1 `LinkTelegramStep` |
| i18n modules | 1 (`join-qr.ts`) | 1 (`onboarding.ts`) |
| API client | `joinApi` (5 methods) | `onboardingApi` (5 methods, same backend endpoints) |

The wizard has one state machine, two entry modes (`?code=…` and `?t=…&tid=…`), and one terminal `LinkTelegramStep`.

## Constraints

- **Backend untouched.** All `/api/join/*` endpoints stay. The frontend just calls them through a renamed client.
- **External links must keep working.** Anyone who bookmarked `/join?code=…` or `/join/qr?t=…&tid=…` gets a 200 with a redirect to `/onboard?…`. Use Next.js `redirect()` server-side; no flash of unstyled content.
- **No behavior change.** The same inputs produce the same backend calls and the same final state. Refactor only the shell.
- **Multi-agent in flight.** This repo has other agents committing in parallel. Stage explicit file paths only. Don't use `git add -A`. After committing, re-check `git status`.
- **YAGNI applies.** No new features, no "while we're here" cleanups outside the wizard consolidation.

## Non-goals

- Rewriting `/register`. Different concern (account creation). Out of scope.
- Replacing `/init`. Different concern (tenant creation/listing). Out of scope.
- Backend refactor (move `/api/join/*` → `/api/onboarding/*`). Same endpoints, same paths. Defer.
- New `LinkTelegramStep` features (Mini App shortcut, email reminders). Already in the linked plan.
- Auto-nudge arq job for unlinked members. Already deferred.
- Touching `auth.tsx`, `useAuth()`, the JWT/login flow. Out of scope.

## State Machine

```mermaid
stateDiagram-v2
    [*] --> Entry

    state Entry <<choice>>
    Entry --> Identity: ?t=share&tid=X  (QR path)
    Entry --> Identity: ?code=invite    (invite path)
    Entry --> Register: no params → /register

    state "Wizard" as Identity {
        [*] --> PhoneLookup
        PhoneLookup --> TenantPicker: matches > 1
        PhoneLookup --> Pin: matches = 1 + has_pin
        PhoneLookup --> Confirm: matches = 1 + no pin
        PhoneLookup --> Register: matches = 0
        TenantPicker --> Pin: pick + has_pin
        TenantPicker --> Confirm: pick + no pin
    }

    Pin --> Confirm: verified
    Pin --> Pin: wrong (retry)
    Confirm --> EmailStep: new user (no account)
    Confirm --> LinkTelegram: existing user
    EmailStep --> LinkTelegram: register success
    EmailStep --> EmailStep: validation fail

    Register --> Identity: ?return has tenant context
    Register --> Init: no context

    LinkTelegram --> Done: linked or skip
    Done --> [*]
```

ASCII fallback (for terminals that don't render mermaid):

```
                                 ┌────────────────┐
                                 │  Entry         │
                                 │ /onboard?...   │
                                 │ /register      │
                                 └───────┬────────┘
                                         │
                ┌────────────────────────┼─────────────────────────┐
                │ ?t=share&tid           │ ?code=invite            │ no params
                ▼                        ▼                         ▼
         ┌──────────────┐         ┌──────────────┐         ┌────────────┐
         │  Identity    │         │  Identity    │         │  Register  │
         │  (QR path)   │         │  (invite)    │         │  form      │
         └──────┬───────┘         └──────┬───────┘         └─────┬──────┘
                │                        │                       │
   matches > 1  │ matches = 1 / pick    │ has_pin / no-pin     │
                ▼                        ▼                       ▼
         ┌──────────────┐         ┌──────────────┐         ┌────────────┐
         │ TenantPicker │         │  Pin?        │         │  →Init     │
         └──────┬───────┘         └──────┬───────┘         │ →Identity  │
                │                        │                 │   if return│
                ▼                        ▼                 └────────────┘
         ┌──────────────┐         ┌──────────────┐
         │  Pin?        │ ───────►│  Confirm     │
         └──────────────┘         └──────┬───────┘
                                         │
                  new user ──────────────┤──── existing user
                  ▼                       ▼
         ┌──────────────┐         ┌─────────────────┐
         │  EmailStep   │         │  LinkTelegram?  │
         └──────┬───────┘         └────────┬────────┘
                │ success                   │ yes / skip
                └─────────────┬─────────────┘
                              ▼
                       ┌─────────────┐
                       │  Done       │ → /t/{tid}
                       └─────────────┘
```

## Files

| Status | Path | Purpose |
|---|---|---|
| Create | `frontend/app/(public)/onboard/page.tsx` | New wizard shell with entry detection |
| Create | `frontend/components/onboarding/IdentityStep.tsx` | Generic phone/code step (QR vs invite variant) |
| Create | `frontend/components/onboarding/TenantPickerStep.tsx` | Multi-tenant picker for QR matches > 1 |
| Create | `frontend/components/onboarding/PinStep.tsx` | PIN gate |
| Create | `frontend/components/onboarding/ConfirmStep.tsx` | Confirm claim |
| Create | `frontend/components/onboarding/EmailStep.tsx` | New-user email/password |
| Create | `frontend/components/onboarding/LinkTelegramStep.tsx` | Terminal step (from `260929-1837` plan) |
| Create | `frontend/lib/i18n/locales/en/onboarding.ts` | New unified i18n module |
| Create | `frontend/lib/i18n/locales/vi/onboarding.ts` | Vietnamese |
| Delete | `frontend/app/(app)/join/page.tsx` | Redirect stub → `/onboard?code=…` |
| Delete | `frontend/app/(app)/join/qr/page.tsx` | Redirect stub → `/onboard?t=…&tid=…` |
| Delete | `frontend/components/join/qr/QrPhoneStep.tsx` | Replaced by `IdentityStep` |
| Delete | `frontend/components/join/qr/QrTenantPickerStep.tsx` | Replaced by `TenantPickerStep` |
| Delete | `frontend/components/join/qr/QrPinStep.tsx` | Replaced by `PinStep` |
| Delete | `frontend/components/join/qr/QrConfirmStep.tsx` | Replaced by `ConfirmStep` |
| Delete | `frontend/components/join/qr/QrEmailStep.tsx` | Replaced by `EmailStep` |
| Delete | `frontend/lib/i18n/locales/{en,vi}/join-qr.ts` | Replaced by `onboarding.ts` |
| Modify | `frontend/app/(auth)/register/page.tsx` | Honor `?return=/t/X` → redirect to `/onboard?…` after success |
| Modify | `frontend/lib/api.ts` | Rename `joinApi` → `onboardingApi`; same backend paths |
| Modify | `frontend/lib/i18n/locales/{en,vi}/index.ts` | Replace `join-qr` export with `onboarding` |

## Reuse from the existing app

- `telegramApi.getLinkToken()` + `telegramApi.getStatus()` already in `frontend/lib/api.ts:944` — the `LinkTelegramStep` mounts these directly.
- `LinkTelegramStep` itself is built in `plans/260929-1837-telegram-onboarding-link` (Phase 2). This plan just imports it as the terminal step of `/onboard`.
- `JoinService.check_phone`, `verify_pin`, `claim` in `backend/app/services/join/service.py` are the existing onboarding backend. The new generic step components call them unchanged.
- `PasswordResetToken` pattern (single-use, atomic UPDATE-claim) is the model for single-use token enforcement in the linked plan.

## Phases

- [Phase 01 — Redirect stubs + wizard shell](phase-01-wizard-shell.md)
- [Phase 02 — Generic step components](phase-02-generic-steps.md)
- [Phase 03 — LinkTelegram terminal step (mount only)](phase-03-link-telegram-step.md)
- [Phase 04 — i18n cleanup + API rename](phase-04-i18n-api-cleanup.md)
- [Phase 05 — Tests + smoke](phase-05-tests-smoke.md)

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/frontend

# 1. Type check
bun run typecheck

# 2. Unit tests
bun test

# 3. Manual smoke (both entry modes + LinkTelegram):
#    a) /onboard?code=ABC123 → step through to /t/{tid}
#    b) /onboard?t=<share>&tid=<id> → phone lookup → confirm → /t/{tid}
#    c) /onboard?t=…&tid=… → phone has 0 matches → /register → /onboard?return=… → finish
#    d) /onboard?code=… → "Yes, link my Telegram" → bot /start tg_… → land on /t/{tid}
```

## Rollback

Phase-by-phase revert. Each phase is independently deployable.

1. **Phase 01** — Revert `/onboard` creation; old `/join` + `/join/qr` still work (the QR flow was working before this plan).
2. **Phase 02** — Revert step components; `/onboard` shell stays but uses old `Qr*Step` imports.
3. **Phase 03** — Drop `LinkTelegramStep`. Old terminal redirects skip it.
4. **Phase 04** — Revert i18n rename; `onboarding.ts` keeps `join-qr.ts` keys as aliases until cleanup.

No data loss. No backend migrations. Pure frontend refactor.

## Out-of-scope follow-ups

- Backend endpoint rename (`/api/join/*` → `/api/onboarding/*`)
- `Register` page merging with `/onboard` (could become `/onboard?register=1`)
- `LinkTelegramStep` Mini App shortcut
- Auto-nudge arq job for unlinked members
- Showing the link prompt from `/init` for users who already have tenants
