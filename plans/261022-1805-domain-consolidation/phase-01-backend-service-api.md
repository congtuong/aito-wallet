---
title: "Phase 01 — Backend gains the service API MCP will call"
status: done
---

# Phase 01 — Backend gains the service API MCP will call

## Outcome

Backend accepts internal service calls and owns the six capabilities MCP
had and backend did not. Verified live against the dev stack: all six
routes answer over HTTP with the service credential, and a forged
`X-Member-Id` from another tenant is refused.

What landed:

- **Service auth** — `X-Service-Key` proves *who* is calling;
  `X-Member-Id` names the acting member, which backend re-reads from its
  own database. The member must belong to the route's tenant and must not
  be archived. The key grants no authority: `get_admin_member` and friends
  still read the role off the resolved member, so a service call as a
  plain member still gets 403 on an admin route.
- **6 capabilities** — `POST .../cash-outs/validate`,
  `POST .../cash-outs/{id}/reopen`, `POST .../settlements/{batch_id}/cancel`,
  `PATCH /api/transfers/{tenant_id}/{transfer_id}`,
  `POST .../members`, `GET .../members/resolve`.
- **Member create yields a usable member** — linked to an account, or a
  ghost with a 6-digit PIN returned exactly once in the response. This
  was the bug MCP's `add_member` had: it wrote `user_id=NULL` with no
  `pin_hash`, so agent-added members could not authenticate at all.

Two bugs were found and fixed while building this:

1. **Re-closing a reopened cash out dropped the debt.**
   `_sync_settlement_transfers` found the withdrawn transfer for the
   split, updated its amount — and left it `cancelled`. The member's
   debt silently vanished on the second close. The transfer is now
   reactivated, but only when no money ever moved through it.
2. **`POST /members` returned `pin_hash: null`** for the member it had
   just given a PIN to. The row is re-read after the PIN is issued.

A third gap showed up when the service credential was exercised against
the live stack: `POST /events` and `POST /events/{id}/vote` hung off
`get_verified_tenant_member`, a *different* dependency from
`get_tenant_member`, and it knew nothing about the service path — the
events write-path answered `401` to a valid service credential. Phase
03 ports MCP's `create_event`/`event_vote` over HTTP, so this had to be
fixed here rather than then.

The fix keeps the two branches apart. The email-verification gate
exists to stop a *self-registered, unverified account* from writing to
tenant state; an internal caller is re-authenticated and its member
claim re-validated against the database, so the gate does not apply to
it — which is also what keeps the agent path's authorization exactly as
it was before MCP became an HTTP client. The JWT branch is unchanged
and still refuses unverified users with `403 email_not_verified`.

The frontend's `POST /members` had been dead since the ghost deprecation
(405). Reviving it means the UI must show the PIN — the created member's
only credential. `PinRevealDialog` does that, and `ResetPinButton` now
shares it instead of duplicating the dialog.

## Context

MCP is going to become an HTTP client of backend. Today it cannot: backend
only accepts user/ghost JWTs (`get_tenant_member` →
`get_member_or_user`), and the Telegram entry path carries **no JWT at all** —
`agents/app/agent/factory.py:125` forwards `Authorization` only when
`auth_token_var` is set, and the Telegram bot never sets it.

So backend needs a second, service-to-service way in — one that carries the
*acting member* so backend can keep doing the authorization decisions it
already owns (`get_admin_member`, `get_tenant_member`).

While we are here, backend also has to grow the capabilities MCP has and
backend does not. Today those live as MCP-local logic on top of MCP's drifted
ORM; they have to become backend endpoints, or the duplication survives.

## Requirements

- A service credential path that resolves the acting member from
  `X-Tenant-Id` + `X-Member-Id` and **re-validates** the membership against
  backend's own DB (MCP's claim is not trusted).
- The acting member's identity must reach every existing route's dependency
  unchanged, so no route needs rewriting.
- The 6 missing capabilities become backend endpoints with the same
  authorization semantics MCP had:
  1. `POST .../cash-outs/validate` — dry-run split validation, no writes.
  2. `POST .../cash-outs/{id}/reopen` — reopen a closed/cancelled cash out.
  3. `POST .../settlements/{batch_id}/cancel` — cancel a pending batch.
  4. `PATCH /api/transfers/{tenant_id}/{transfer_id}` — update a transfer.
  5. `POST .../members` — create a member. **Backend has no member-create
     route today**; MCP's `add_member` wrote `user_id=NULL` with no
     `pin_hash`, so agent-added members could not authenticate. The new
     endpoint creates a usable member: linked user or ghost with a PIN.
  6. `GET .../members/resolve` — name → UUID, exact match, tenant-scoped.
- Member removal archives (never hard-deletes). Member listing excludes
  archived by default.
- Every new endpoint is covered by a backend test.

## Files

| File | Change |
|------|--------|
| `backend/app/shared/dependencies.py` | `get_tenant_member` gains the service-credential path; membership re-validated from backend's DB |
| `backend/app/shared/service_auth.py` | new — service key check, acting-member resolution |
| `backend/app/dependencies.py` | `get_verified_tenant_member` gains the service path too — the events write-path hung off it and answered 401 to a valid service credential |
| `backend/app/config.py` | `SERVICE_API_KEY` setting |
| `backend/app/routers/cash_outs.py` | `validate` + `reopen` routes |
| `backend/app/routers/settlements.py` | `cancel` route |
| `backend/app/routers/transfers.py` | `PATCH` route |
| `backend/app/routers/members.py` | `POST` (create) + `resolve` routes |
| `backend/app/services/cash_outs/service.py` | split validation extracted so `validate` and `create` share it; `reopen`; re-close reactivates a withdrawn transfer |
| `backend/app/services/members/service.py` | member create honours `user_id` **or** issues a PIN for a ghost |
| `backend/app/services/settlements/service.py` | cancel a pending batch |
| `backend/app/services/transfers/service.py` | update a transfer |
| `backend/app/schemas/*.py` | request/response schemas for the new routes |
| `backend/tests/test_service_auth.py` | new — service key path, forged headers rejected |
| `backend/tests/test_members.py` | member create + resolve |
| `backend/tests/test_cash_outs.py` | validate + reopen |
| `backend/tests/test_settlements.py` | cancel |
| `backend/tests/test_transfers.py` | update |
| `frontend/components/members/PinRevealDialog.tsx` | new — shows a plaintext PIN once; shared by create and reset |
| `frontend/components/members/CreateMemberForm.tsx` | surfaces the PIN the create call returns |
| `frontend/components/members/ResetPinButton.tsx` | uses the shared dialog instead of its own copy |
| `frontend/components/QuickActionOverlay.tsx` | same PIN surfacing on the quick-action create |
| `frontend/lib/api.ts`, `frontend/lib/types.ts` | `MemberCreateResponse` carries the PIN |
| `frontend/components/members/__tests__/CreateMemberForm.test.tsx` | new — the PIN is shown; the list refresh waits for it |
| `.sentrux/rules.toml` | new — the layering rules `sentrux check` enforces |
| `.env.example`, `docker-compose.yml` | `SERVICE_API_KEY` wiring |

## Steps

1. Service auth first, in isolation: `SERVICE_API_KEY` + a resolver that
   loads the member by id, checks `tenant_id`, and rejects a mismatched
   tenant. Wire it into `get_tenant_member` **behind** the existing JWT
   path so the JWT behaviour is untouched.
2. `resolve` route — exact-name lookup, tenant-scoped, archived excluded.
   This is the piece MCP needs to keep its name-based arguments.
3. Member create. Decide linked-vs-ghost here, and make the PIN path
   explicit (a created member without a user must get a PIN, or it cannot
   log in — that is the bug being fixed).
4. `validate` (dry-run), `reopen`, `cancel`, `PATCH transfer` — each in the
   service layer first, route second, so the logic stays in `services/`.
5. Tests for every new route, including the negative cases: wrong tenant,
   archived member, non-admin, missing key.

## Validation — done

- `cd backend && uv run pytest` — **561 passed** (513 before this phase,
  48 new).
- `sentrux check .` — **all rules pass** (10 rules checked). The rules
  file was written in this phase; the layering it encodes (routers →
  services → shared → models → utils) is the one the codebase already
  follows. Repo quality signal **5079–5080**, up from 5058.
- Live dev stack, `curl` against the running backend:
  - service key + member id → `200` on `GET .../members/resolve`
  - no key → `401 Not authenticated`
  - wrong key → `401 Invalid service credentials`
  - member of another tenant → `404 Member not found`
  - `X-Tenant-Id` disagreeing with the route → `403 Tenant mismatch`
  - service key as a non-admin → `403 Admin permissions required`
  - unrelated member reopening a cash out → `403 Access denied`
- All six capabilities exercised live over HTTP: member create (ghost
  + PIN, and linked), name resolve, dry-run validate (valid and invalid
  drafts), cash-out create → close → reopen → re-close, transfer PATCH,
  settlement create → cancel → cancel-again.
- The events write-path exercised live with the service credential:
  `POST /events` → `201`, `created_by_name` = the acting member.
- Frontend: `bun test` — **374 passed** (2 new). `bunx tsc --noEmit` —
  clean. `bun run lint` — no new warnings.
- **Browser check** (real Chrome via agent-browser, live stack): created
  a member through the UI → the PIN dialog appeared → the revealed PIN
  (`369358`) authenticated that member through `POST /api/auth/ghost-login`
  → `access_token` issued. The created member can actually log in.
- Test data created during the live checks was deleted afterwards; the
  database is back to its prior row counts.

## Risk / rollback

- The dependency change touches every route. Mitigation: the JWT path is
  byte-identical and the whole existing suite exercises it.
- Rollback: the service path is additive — deleting it restores today's
  behaviour with no route churn.
