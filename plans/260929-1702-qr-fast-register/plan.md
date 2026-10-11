---
title: "QR Fast-Register (Phone-First Multi-Tenant Ghost Match)"
description: "Add a per-tenant QR code entry point so visitors can scan, enter their phone, and either claim an existing ghost profile or fall back to the standard onboarding flow."
status: pending
priority: P2
effort: 6h
issue:
branch: tuongbck/feat/harness-app
tags: [feature, frontend, backend, auth]
blockedBy: []
blocks: []
created: 2026-09-29
---

# QR Fast-Register — Phone-First Multi-Tenant Ghost Match

## Overview

Add a per-tenant QR code that any visitor can scan with their phone camera to
open a web URL. The landing page collects a phone number first. If the phone
matches an existing ghost member (across any tenant the user might play in),
the user picks which tenant to claim, verifies with that tenant's PIN when one
exists, confirms the claim, and registers with just email + password. If no
ghost matches, the visitor falls back to the standard registration flow.

Reuses the existing per-tenant `share_token` UUID (already gates the iCal feed
and ghost portal) so a single admin rotation invalidates every public URL
surface for that tenant.

No database schema change. New backend endpoints are anonymous and gated by
`share_token` + `tenant_id`. New frontend pages reuse the existing QR rendering
library (`qrcode`), locale/i18n, toast, and form primitives.

## Cross-Plan Dependencies

| Relationship | Plan | Status |
|---|---|---|
| Blocks | nothing | — |

## Phases

| Phase | Name | Status |
|---|---|---|
| 1 | [Backend: Phone-Match Lookup](./phase-01-backend-phone-match.md) | Pending |
| 2 | [Backend: PIN Verify + Claim Endpoints](./phase-02-backend-pin-claim.md) | Pending |
| 3 | [Frontend: QR Landing Page + Wizard](./phase-03-frontend-qr-wizard.md) | Pending |
| 4 | [Frontend: QR Render in Tenant Settings + i18n + Tests](./phase-04-frontend-qr-settings.md) | Pending |

## Scope Challenge

- **Existing code reuse:** `MemberService.auto_link_ghost` (members/service.py:159),
  `TenantService.join` ghost-match logic (tenants/service.py:100-116),
  `verify_share_token` (shared/dependencies.py:133), `GhostPortalLimiter`
  (middleware/ghost_rate_limit.py), `share_token` column on Tenant, `qrcode`
  npm package (used by `BankTransferQrRenderer.tsx`), `captureShareTokenFromUrl`
  helper, `useAuth().register` flow, `QuickSignUpCard` compact form.
- **Requested scope (delivered in full):** render QR per tenant; phone-first
  lookup; multi-tenant ghost list; tenant picker; PIN verify when ghost has
  one; confirm step; claim = create user + link ghost; no-match → register
  fallback.
- **Complexity:** ~10 new files (1 router, 1 service, 1 schema, 4 frontend
  components, 1 page, 2 test files) + ~3 modified. New abstractions: 1 service
  class (`JoinService`), 1 router (`/api/join`). 4 phases.
- **Selected mode:** HOLD SCOPE (no `--yagni` flag).

## Dependencies

- Backend: FastAPI, SQLAlchemy async, Pydantic v2, `app.utils.phone.normalize_or_none`,
  `app.middleware.ghost_rate_limit.GhostPortalLimiter`,
  `app.shared.dependencies.verify_share_token`, `app.auth.password`.
- Frontend: Next.js 16 App Router, React 19, `qrcode`, `sonner`, shadcn/ui
  primitives, `useAuth`, `useLocale`, `captureShareTokenFromUrl`.
- No new third-party deps.

## Decisions Locked From Brainstorm

- QR encodes `https://<host>/join/qr?t=<share_token_uuid>&tid=<tenant_uuid>`.
- Phone-first. Reuse `normalize_or_none` for E.164.
- Multi-tenant ghost list (one phone = many ghosts across tenants).
- Per-ghost PIN verification (PIN is tenant-scoped).
- Confirm-claim step before account creation.
- Rate-limit via `GhostPortalLimiter` extension: 10/hr per IP for
  phone-match + 5/hr per `(tenant_id, member_id)` for PIN verify.
- No-match → redirect to existing `/register?return=<encoded>`.

## Unresolved (carry into cook)

- After "No, wrong person" in confirm step → re-pick from list or re-enter
  phone? UX micro-detail; default = return to phone step.
- `/register` return-path needs to support pre-filling phone + `tid`. May
  require a small change to the register page. Will be confirmed in Phase 4.

## Validation

- `cd backend && pytest tests/test_join_qr.py -v` — passes after Phase 2.
- `cd frontend && bun test components/join` — passes after Phase 3.
- `cd backend && ruff check app/routers/join.py app/services/join/` — clean.
- `cd frontend && bun run lint` — clean.