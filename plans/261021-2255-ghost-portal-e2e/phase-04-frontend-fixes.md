---
title: "Phase 04 — Frontend ghost-portal fixes"
phase: 04
status: done
depends_on: []
---

# Phase 04 — Frontend ghost-portal fixes

## Goal
The browser can actually complete the ghost portal: reach the PIN page
anonymously, keep the session alive in the app shell, and get a per-member
PIN link from the admin side.

## Changes
| Area | Change |
|------|--------|
| `frontend/middleware.ts` | the token-cookie gate no longer covers `/t/{tenantId}/share/pin` — an anonymous visitor must be able to open the PIN page |
| `frontend/lib/context/auth.tsx`, `frontend/lib/api.ts`, `frontend/app/(app)/layout.tsx` | a ghost session must not be wiped by a 401 from a user-scoped endpoint (notifications) and must resolve its tenant in the app shell |
| `frontend/lib/context/storage.ts` usage | the PIN page persists the tenant id so the dashboard resolves the tenant after the PIN login |
| `frontend/app/(public)/t/[tenantId]/share/pin/page.tsx` | `invalid_share_token` → new toast key; `?member_id=` pre-fills the member-id field |
| members UI | a copy action that produces `${origin}/t/{tenantId}/share/pin?share_token=…&member_id=…`, built by a pure helper in `frontend/lib/helpers/member-pin-link.ts` |
| i18n | new keys in `en` and `vi` |

## Tests
- `frontend/__tests__/middleware.test.ts` — the gate behaviour (PIN page open, dashboard gated, share landing open).
- `frontend/lib/__tests__/member-pin-link.test.ts` — the link builder.
- `frontend/app/(public)/t/[tenantId]/share/pin/__tests__/share-pin.test.tsx` — extended for the new error code and the pre-filled member id.

## Validation
```bash
cd frontend && bun test && bun run lint && bun run build
```

## Result
`bun test` → 371 passed · `bun run lint` → 0 errors · `bun run build` → success.

A guest session is now handled in three places: the global notification
feed is skipped for guests (it is user-scoped and always answers 401 for
them), a failed refresh routes a guest back to the tenant's share page
instead of `/login` (`frontend/lib/helpers/ghost-session.ts` reads the `ghost`
claim out of the stored token), and the PIN page persists the tenant id so
the app shell resolves the active tenant.

## Risk
- A guest session that gets a 401 from a user-scoped endpoint could still
  be killed by the generic "refresh failed → clear tokens → redirect to
  `/login`" path in `lib/api.ts`. The fix must not weaken that path for
  real users — the guest branch only changes the redirect target, the
  token clearing is unchanged.
