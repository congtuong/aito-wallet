---
title: Events feature delivered across 8 phases
date: 2026-09-27
summary: Backend frontend MCP tests ruff clean
---

# Events feature delivered across 8 phases

> Note: written directly to disk — `ak journal create` CLI fails with
> `rename: invalid argument` on this filesystem (cross-device rename), but the
> skill specifies local journaling as the default source of truth.

## What happened
Delivered the full Events feature in 8 phases per
`plans/260927-2135-events/plan.md`:

1. Backend models (`Event`, `EventVote`) + Alembic migration 016
2. Backend services (`service.py`, `votes.py`, `conversion.py`)
3. Backend routers + 19 pytest tests — 355/355 backend tests pass
4. Frontend foundation: types, `eventApi`/`ghostEventApi` in `lib/api.ts`,
   nav-config, i18n keys
5. Frontend list/create pages with `EventsListView` + `EventCreateForm`
6. Frontend detail page + `ConvertEventDialog` with `SplitEditor`
7. Ghost public share page at `/t/[tenantId]/share/events/[id]`
8. MCP event tools: `create_event`, `list_events`, `event_vote`,
   `event_close_voting`, `event_convert`

## Decision
MCP and backend are **separate Python packages** with their own dependency
surfaces. `mcp/app/tools/event_tools.py` initially imported `app.services.events`
(backend path) which fails. Fixed by mirroring the minimal slice inside MCP:

- `mcp/app/models/event.py` — `Event` + `EventVote` mirroring backend schema
- `mcp/app/repositories/event_repo.py` — direct DB ops
- `mcp/app/schemas/event.py` — minimal Pydantic mirror

`event_convert` validates split math and returns `ready_payload` +
`next_step: create_expense` so the orchestrator chains into existing
`create_expense` / `close_expense` MCP tools. Avoids duplicating transfer-sync
logic across packages.

## Evidence
- `cd mcp && uv run python -c "from app.tools.event_tools import create_event, list_events, event_vote, event_close_voting, event_convert"` → ok
- `cd mcp && uv run ruff check app/tools/event_tools.py app/schemas/event.py app/models/event.py app/repositories/event_repo.py` → All checks passed; zero new errors (37 baseline errors pre-existed in unrelated files)
- `cd mcp && uv run pytest -x --tb=short` → 120 passed in 7.67s (11 new event tests + 109 pre-existing)
- MCP tool registration confirmed: `event tools registered: ['create_event', 'list_events', 'event_vote', 'event_close_voting', 'event_convert']`

## Files (events feature only — commit explicitly per CLAUDE.md rules)

**Backend**
- `backend/app/main.py`
- `backend/app/models/__init__.py`
- `backend/app/shared/dependencies.py`
- `backend/alembic/versions/016_add_events_tables.py`
- `backend/app/models/event.py`
- `backend/app/routers/events.py`
- `backend/app/routers/ghost_events.py`
- `backend/app/schemas/event.py`
- `backend/app/services/events/__init__.py`
- `backend/app/services/events/service.py`
- `backend/app/services/events/votes.py`
- `backend/app/services/events/conversion.py`
- `backend/tests/test_events.py`
- `backend/tests/test_ghost_events.py`

**Frontend**
- `frontend/app/(app)/t/[tenantId]/events/page.tsx`
- `frontend/app/(app)/t/[tenantId]/events/new/page.tsx`
- `frontend/app/(app)/t/[tenantId]/events/[id]/page.tsx`
- `frontend/app/(public)/t/[tenantId]/share/events/[id]/page.tsx`
- `frontend/components/events/EventStatusPill.tsx`
- `frontend/components/events/EventsListView.tsx`
- `frontend/components/events/EventCreateForm.tsx`
- `frontend/components/events/ConvertEventDialog.tsx`
- `frontend/lib/types.ts`
- `frontend/lib/api.ts`
- `frontend/lib/nav-config.ts`
- `frontend/lib/i18n/locales/en/common.ts`
- `frontend/lib/i18n/locales/en/events.ts`
- `frontend/lib/i18n/locales/en/index.ts`
- `frontend/lib/i18n/locales/vi/common.ts`
- `frontend/lib/i18n/locales/vi/events.ts`
- `frontend/lib/i18n/locales/vi/index.ts`

**MCP**
- `mcp/app/main.py`
- `mcp/app/models/event.py`
- `mcp/app/repositories/event_repo.py`
- `mcp/app/schemas/event.py`
- `mcp/app/tools/event_tools.py`
- `mcp/tests/conftest.py`
- `mcp/tests/test_event_tools.py`

## Next steps
- Commit per CLAUDE.md rules: stage explicit paths only from the lists above.
  Do NOT sweep `.omc/`, `agents/`, frontend motion/dashboard work that other
  agents touched.
- Optional follow-up: add MCP test asserting `event_convert` rejects
  `custom_amounts` mismatch (today only `percentage` is covered).
