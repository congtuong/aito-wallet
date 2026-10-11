---
title: Restore Ghost Portal
slug: restore-ghost-portal
date: 2026-10-07
status: awaiting-approval
---

# Restore Ghost Portal

## Outcome

Light, fast PIN-based login for any active tenant member. Ghost rows
(`user_id IS NULL`) get a portal via PIN; real-user rows (`user_id` set)
gain an alternate auth that still works against main-app endpoints.
Share landing exposes both paths:
- `/register` (real-user onboarding via `send-code`/`verify-code` API)
- `/share/pin` (PIN login — works for ghost AND real-user alternate auth)

No password-only fallback through the share portal: every member who logs
in via the share path uses a PIN.

## Constraints

- TDD discipline: red→green per phase
- SOLID, KISS, DRY
- Never `git add -A` / `git add .` (explicit paths only)
- DB backup before schema change
- Plan/draft/test artifacts only inside `plans/` and `tests/`
- No markdown files outside `plans/` or `docs/`

## Non-goals

- Admin-side "create ghost as admin" UI (admin-side ghost management
  is **only** PIN reset — no other admin actions on ghost rows)
- Self-service PIN reset / recovery flow (admin-driven only)
- Direct-signup (no share context) phone-match merge
- Reversing `event_votes.voter_kind` deprecation
- Password-based login through the share portal (PIN is mandatory for
  share-portal access)

## Acceptance criteria

- `cd backend && uv run pytest --tb=short` — full suite green
- `cd frontend && bun test` — full suite green
- `cd frontend && bun run lint` — zero errors
- Browser E2E: share landing → `/share/pin` → PIN → `/t/<id>/dashboard`
- Browser E2E: 5 wrong PINs → 429, 10 → 423 (locked)
- Browser E2E: real-user PIN-login JWT works on `/t/<id>/dashboard`
- Browser E2E: ghost-merge via share-context register invalidates old
  ghost JWT (`auth_version` mismatch → 401)

## Security items

1. Rate limit `POST /api/auth/ghost-login`: 5 attempts / 15 min per
   `(member_id, ip)` → 429
2. Lockout: 10 failed / 24h per `member_id` → `pin_disabled_at` set, 423
3. bcrypt cost 12 for `pin_hash`
4. Audit log row on every attempt (success + failure)
5. Ghost JWT TTL 8h (`GHOST_JWT_EXPIRE_MINUTES`)
6. `auth_version` bumped on PIN change / clear / merge; JWT carries it;
   dep verifies on every member-scoped request
7. `get_member_or_user` verifies `tenant_id` claim matches path param

## Phase index

- [phase-01-schema-model.md](phase-01-schema-model.md) — migration 037,
  `TenantMember` model update, drop `conftest` shim
- [phase-02-ghost-login-security.md](phase-02-ghost-login-security.md) —
  service + endpoint + rate-limit + lockout + audit + dep
- [phase-03-register-merge.md](phase-03-register-merge.md) — atomic
  phone-match merge on share-context register
- [phase-04-frontend-share-pin.md](phase-04-frontend-share-pin.md) —
  `/t/<id>/share/pin` page restored
- [phase-05-frontend-guest-badge.md](phase-05-frontend-guest-badge.md) —
  Guest badge in members list
- [phase-05b-admin-pin-reset.md](phase-05b-admin-pin-reset.md) —
  admin-only `Reset PIN` endpoint + button (the only admin-side
  ghost-management action)
- [phase-06-verify-docs.md](phase-06-verify-docs.md) — full test runs +
  docs updates

## Critical files

### New

- `backend/alembic/versions/037_ghost_restore.py`
- `backend/app/services/auth/ghost_login.py`
- `backend/app/services/auth/pin_reset.py`
- `backend/app/routers/members.py` (admin reset-pin endpoint)
- `backend/tests/test_ghost_schema.py`
- `backend/tests/test_ghost_login.py`
- `backend/tests/test_register_ghost_merge.py`
- `backend/tests/test_admin_pin_reset.py`
- `frontend/app/(public)/t/[tenantId]/share/pin/page.tsx`
- `frontend/app/(public)/t/[tenantId]/share/pin/__tests__/share-pin.test.tsx`
- `frontend/components/members/GuestBadge.tsx`
- `frontend/components/members/ResetPinButton.tsx`
- `frontend/app/(app)/t/[tenantId]/members/__tests__/members-list.test.tsx`
- `frontend/app/(app)/t/[tenantId]/members/__tests__/reset-pin.test.tsx`

### Modified

- `backend/app/models/tenant_member.py`
- `backend/app/services/tenants/service.py`
- `backend/app/services/members/service.py`
- `backend/app/services/auth/service.py`
- `backend/app/routers/auth.py`
- `backend/app/shared/dependencies.py`
- `backend/app/config.py`
- `backend/tests/conftest.py` (drop shim)
- `frontend/lib/api.ts`
- `frontend/lib/i18n/locales/{en,vi}/share.ts`
- `frontend/lib/i18n/locales/{en,vi}/index.ts`
- `frontend/lib/i18n/locales/{en,vi}/members.ts`
- `frontend/components/members/MemberListItem.tsx`
- `PLAN.md`
- `AGENTS.md`
- `docs/feature/member-management.md`
- `docs/feature/share-onboarding.md`