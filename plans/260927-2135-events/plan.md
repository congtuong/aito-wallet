---
plan_id: 260927-2135-events
title: Events — vote-to-join, convert to shared expense
status: draft
created: 2026-09-27T21:35:37+07:00
branch: tuongbck/feat/harness-app
---

# Plan — Events: vote-to-join, then convert to shared expense

## Context

CourtPay models **expenses** (CashOut) and **settlements** (Transfer). It has no concept of a planned group activity that needs head-count before money is committed.

User wants a lightweight "event" layer:

1. Any tenant member creates an event (title, description, date, location).
2. Tenant members **and** share-link ghost guests can vote "I'm in" to join.
3. Voting closes manually by the host.
4. Host converts the closed event into a CashOut, choosing the split among the voters at convert time.

**Outcome**: single source of truth for "who said yes" that survives into the actual expense; ghost + member split handled the same way (one voter pool, one CashOut).

**Confirmed design decisions**:

- Generic events (not sport-specific)
- Manual voting close + flexible split on convert (equal / custom / percentage / host-pays-all)
- Voter pool = tenant members + ghost guests (one unified table)

## Phase Index

| Phase | File | Scope | Files |
|---|---|---|---|
| 01 | [phase-01-backend-foundation.md](phase-01-backend-foundation.md) | Models + Alembic migration + Pydantic schemas | 3 new + 1 edit |
| 02 | [phase-02-backend-services.md](phase-02-backend-services.md) | EventService + votes + conversion | 4 new |
| 03 | [phase-03-backend-routers-tests.md](phase-03-backend-routers-tests.md) | Routers (auth + ghost) + pytest | 4 new + 1 edit |
| 04 | [phase-04-frontend-foundation.md](phase-04-frontend-foundation.md) | Types + API + nav + i18n + QuickActions create-event tile | 2 new + 7 edit |
| 05 | [phase-05-frontend-list-create.md](phase-05-frontend-list-create.md) | List + create pages + components | 5 new + 0 edit |
| 06 | [phase-06-frontend-detail-convert.md](phase-06-frontend-detail-convert.md) | Detail page + convert dialog | 2 new + 1 edit |
| 07 | [phase-07-frontend-ghost.md](phase-07-frontend-ghost.md) | Ghost event portal page | 1 new + 1 edit |
| 08 | [phase-08-agent-tools.md](phase-08-agent-tools.md) | Copilot tools + factory wiring | 1 new + 1 edit |

## Data Model (summary)

**`events`** — `id, tenant_id, title, description, event_date, location, created_by_member_id, host_paid_by_member_id (nullable), cash_out_id (nullable), status ('open'|'voting_closed'|'converted'|'cancelled'), voting_closed_at, converted_at, created_at, updated_at`.

**`event_votes`** — `id, event_id (FK CASCADE), voter_member_id, voter_kind ('member'|'ghost'), voter_name_snapshot, voter_user_id (nullable), voted_at`. Unique on `(event_id, voter_member_id)`.

Single Alembic revision; no backfill.

## API surface

**Authenticated (`/api/tenants/{tenant_id}/events/*`)**: `POST`, `GET`, `GET /{id}`, `PATCH /{id}`, `DELETE /{id}`, `POST /{id}/close-voting`, `POST /{id}/vote`, `DELETE /{id}/vote`, `POST /{id}/convert`.

**Ghost (`/api/ghost/events/*`)**: `POST /{event_id}/vote`, `DELETE /{event_id}/vote`, `GET /{event_id}`.

## Reused existing pieces (do not reimplement)

- `CashOutService.create()` (`backend/app/services/cash_outs/service.py`) — handles split + participants + creates transfers
- `get_tenant_member` (`backend/app/shared/dependencies.py`) — ghost token handling
- `NotificationService` (`backend/app/services/notifications/service.py`) — pluggable channels
- `SplitEditor` (`frontend/components/forms/SplitEditor.tsx`) — convert dialog split map
- `MemberSelector` (`frontend/components/MemberSelector.tsx`) — paid_by picker
- `usePaginatedData<T>` (`frontend/lib/hooks/use-paginated-data.ts`) — list page hook

## Verification (end-to-end)

```bash
cd backend && alembic upgrade head
cd backend && pytest tests/test_events.py tests/test_ghost_events.py -x --tb=short
cd backend && ruff check .
docker compose up -d backend && curl http://localhost:8000/health

cd frontend && bun run build
cd frontend && bun run lint
cd frontend && bun test
```

Manual happy path:

1. Tenant member creates event
2. 2 members + 1 ghost vote
3. Host closes voting
4. Host converts with `equal` split
5. Assert: 1 CashOut + (N-1) Transfer rows + notifications sent

## Risks (top 3)

- **Ghost token expiry mid-vote** → `get_tenant_member` returns 401; client redirects to PIN re-auth
- **Voter deleted between voting and conversion** → 409 listing which voters are gone (v1: host deletes + recreates)
- **Custom split sum mismatch** → server validates + 422 with diff

## Out of scope

- Event comments / chat
- iCal export / calendar view
- Pre-event reminder notifications
- Recurring events (separate `RecurringCashOut` table exists for expenses; events stay one-shot)
- Event templates
