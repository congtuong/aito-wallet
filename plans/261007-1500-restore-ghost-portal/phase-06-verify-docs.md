---
phase: 6
title: Verify + Docs
status: draft
depends-on: [1, 2, 3, 4, 5]
---

# Phase 6 — Verify + Docs

## Goal

Full test runs green. Browser E2E for ghost flow + brute-force + merge
invalidation. Doc files updated to reflect new state.

## Verification commands

```bash
# Backend
cd backend
uv run pytest --tb=short
uv run pytest --cov=app --cov-report=term-missing
uv run alembic upgrade head && uv run alembic downgrade -1 && uv run alembic upgrade head

# Frontend
cd frontend
bun test
bun run lint
bun run build
```

All must pass.

### GSAP test mocking

`frontend/setup-tests.ts` already provides a global GSAP mock
(`gsap.context`, `gsap.from`, `gsap.fromTo`, `gsap.to` resolve to no-ops).
Phase 4 and 5b components rely on the mock for fast, deterministic tests.
A test that needs to verify a specific animation fired should spy on the
mock's `from` / `fromTo` calls. Per AGENTS.md:
> "Verify GSAP-heavy pages remain test-safe through mocked animation
> APIs"

Add test assertions:
- `share-pin.test.tsx`: confirm `gsap.from` called with the form ref
- `reset-pin.test.tsx`: confirm `gsap.from` called twice (backdrop +
  dialog) when modal opens

## Browser E2E checklist (manual, incognito)

1. **Ghost login happy path**
   - Share landing `/t/<id>/share?share_token=…` → "Open PIN" button
   - `/t/<id>/share/pin?share_token=…` → paste `member_id` (from admin's
     member list), enter 6-digit PIN
   - Submit → `/t/<id>/dashboard`
   - Members list shows the row with `Guest` badge

2. **Real-user PIN alternate auth**
   - Real user (with `user_id` and `pin_hash` set) opens
     `/t/<id>/share/pin?share_token=…&member_id=…`
   - Enter PIN → lands on dashboard
   - JWT carries `sub=user_id`; main-app endpoints (`/t/new`,
     `/api/tenants`, `/api/auth/me`) still work

3. **Brute force — rate limit**
   - Submit 5 wrong PINs within 15 min from same IP
   - 6th attempt → 429 toast
   - Wait 15 min, retry → works

4. **Brute force — lockout**
   - Spread 10 wrong PINs over hours (or trigger via test harness)
   - 11th attempt → 423 toast
   - Member's `pin_disabled_at` set
   - Admin sees audit log row "locked"

5. **Merge invalidates ghost JWT**
   - Ghost row `g` exists with phone `+84912345678`
   - Real user `u` registers via `/register?share_token=…&tenant_id=…`
     with same phone
   - Verify `g.user_id == u.id`, `g.pin_hash IS NULL`,
     `g.auth_version` incremented
   - Old ghost JWT (from earlier login) → next request 401
     "Member session invalidated"
   - Old refresh token from before merge → `POST /api/auth/refresh-token`
     returns 401 (refresh handler verifies `member_auth_version`)

6. **Admin PIN reset**
   - Visit `/t/<tid>/members` as admin
   - Every row has a `Reset PIN` button
   - Click row → confirm modal → confirm
   - Success modal shows the new 6-digit PIN with copy button
   - The member's old PIN no longer works (try login with old → 401
     `invalid_pin`)
   - Audit log row `pin_reset` visible in `/t/<tid>/activity`

7. **Audit log**
   - Visit `/t/<tid>/activity` as admin
   - See rows: `ghost_login` success + failure, `ghost_merged`,
     `locked`, `pin_reset`

## Doc updates

### `PLAN.md` — Onboarding Flow section

Replace current ghost-free paragraph. Add `/share/pin` route + ghost
JWT + merge steps to the end-to-end flow. Note the security model
(rate limit + lockout + audit).

### `AGENTS.md`

- Drop the hard sentence "Every member is a real user account. The
  legacy ghost-member portal and pre-account rows are deprecated and
  removed; do not reintroduce them."
- Replace with: "Members may be linked to a real `User` account or be
  a ghost (PIN-only). The ghost portal is a light, fast login path
  for casual players; see `docs/feature/share-onboarding.md`."
- Update the "Atomic register+join" pattern to mention merge.

### `docs/feature/member-management.md`

Re-add a "Guest members" section explaining:
- Member can have `user_id=NULL` (ghost) or `user_id=uuid` (linked)
- Guest badge in UI
- PIN is per-member, on `tenant_members.pin_hash`
- Lockout semantics (`pin_disabled_at`)
- Phone-match merge when a real user registers with the same phone
- No admin-side "create guest as admin" UI yet (deferred)

### `docs/feature/share-onboarding.md`

Add the ghost flow as a sibling of the share-CTA real-user flow:

```
Admin copies /t/<id>/share?share_token=…&name=…
   ├─ Real user path: tap CTA → /register → /t/<id>/telegram-link
   └─ Guest path: tap "Open PIN" → /t/<id>/share/pin
        → POST /api/auth/ghost-login { share_token, member_id, pin }
        → JWT with tenant_id + member_id + (ghost or user)
        → /t/<id>/dashboard
```

Add `/share/pin` route to the routes table. Add `POST /api/auth/ghost-login`
API contract. Document security items (rate limit, lockout, audit log).

## Refactor

- If any test files reference removed symbols (e.g. `_fill_user_id_if_missing`),
  drop them.

## Done when

- All test commands pass
- All 6 browser E2E scenarios pass manually
- Doc files updated and grep clean (no stale "every member is a real
  user" sentence)
- Commit: `docs: re-introduce ghost portal docs + onboarding flow`
- Final commit on branch: open PR to `main` (per project rules: do
  not self-merge without review)

## Open questions for reviewer

- Should the share landing's CTA default to `/register` (real-user)
  with "Open PIN" as a secondary link, or vice versa? Current plan
  assumes the former.
- Should we surface "this member has PIN enabled" as a setting on the
  member detail page (admin only) so the admin can revoke the PIN
  without deleting the row?
- Should `auth_version` bump also invalidate refresh tokens (i.e.
  trigger `revoke_refresh_token` for outstanding sessions)?