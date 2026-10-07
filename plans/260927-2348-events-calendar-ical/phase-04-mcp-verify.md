---
phase: 04
title: MCP tool + final verification
depends: [01, 02, 03]
estimated_effort: small
---

## Outcome
MCP exposes the new tenant share token for `create_event` callers. Final verification across backend, MCP, frontend, Docker.

## Scope

### MCP: share token tool
- `mcp/app/schemas/event.py` — add response model `EventShareTokenResponse(token: str)`.
- `mcp/app/tools/event_tools.py` — new function `get_or_create_share_token(db, tenant_id, requester_member_id)` admin-only.
- `mcp/app/main.py` — register `@mcp.tool() share_token(tenant_id, rotate: bool = False)`:
  - Returns `{token, url}` where `url = f"{API_BASE}/api/tenants/{tenant_id}/events.ics?token={token}"`.
  - `rotate=True` calls backend rotate endpoint.
- `mcp/tests/test_event_tools.py` — 2 new tests:
  1. `test_share_token_returns_url` — owner member gets `{token, url}` with non-empty token.
  2. `test_share_token_non_admin_raises` — non-admin raises `ValueError`.

### Backend: token GET endpoint (needed by phase 03)
- `backend/app/routers/ical.py` — add `GET /api/tenants/{tenant_id}/share-token` (auth via `get_tenant_member`; admin or owner only) — returns `{share_token}`. Added in phase 01 to keep server fetch simple.

### Final verification matrix
| Check | Command | Expected |
|-------|---------|----------|
| Backend tests | `cd backend && uv run pytest` | exits 0 (existing 355 + new 8 ICS tests) |
| Backend lint | `cd backend && uv run ruff check .` | zero new errors |
| MCP tests | `cd mcp && uv run pytest` | exits 0 (120 baseline + 2 new) |
| MCP lint | `cd mcp && uv run ruff check app/tools/event_tools.py app/schemas/event.py app/main.py` | zero new errors |
| Frontend build | `cd frontend && bun run build` | exits 0 |
| Frontend lint | `cd frontend && bun run lint` | same as baseline (no new errors) |
| Docker backend | `docker compose build backend && docker compose up -d backend` | healthy after restart |
| Alembic | backend container logs "Alembic upgrade complete" | yes |
| Smoke ICS | `curl -fsS 'http://localhost:8000/api/tenants/<id>/events.ics?token=<t>'` | 200 + valid ICS body |
| Smoke calendar | Browser or curl HEAD on `http://localhost:3000/t/<tenantId>/calendar` | 200 |

## Files
- `mcp/app/schemas/event.py` — edit.
- `mcp/app/tools/event_tools.py` — edit.
- `mcp/app/main.py` — edit.
- `mcp/tests/test_event_tools.py` — edit (add 2 tests).

## Acceptance
- All checks green.
- Container logs clean.
- Manual end-to-end: create event → vote → close voting → visit `/calendar` → see event on its date → click → detail page → Subscribe dialog shows URL → curl that URL → see the new event as VEVENT.
