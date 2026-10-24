---
title: "Phase 02 — MCP HTTP core and the money tools"
status: pending
---

# Phase 02 — MCP HTTP core and the money tools

## Context

MCP today writes to the database itself, through its own copy of the ORM
(`mcp/app/models`, 380 LOC across 14 files) and its own repositories
(778 LOC). The drift is already visible: `mcp/app/models/tenant_member.py`
has 7 columns where backend has 12 — no `archived_at`, no `auth_version`,
no `pin_hash`, no `pin_disabled_at`. And the balance formula in
`mcp/app/services/balance.py` is not the balance formula in
`backend/app/services/members/balance.py`.

Phase 01 gave backend the endpoints and the service-auth path. This phase
replaces MCP's DB access with HTTP, for the group that matters most first:
members, expenses, settlements.

## Requirements

- **One** HTTP client in MCP, one place that knows the backend URL, the
  service key, and how to map a backend error onto MCP's
  `{success, message, data}` envelope.
- The 56 `@mcp.tool` signatures and their docstrings do not change — the
  module skills and the 30 scenarios depend on them.
- The tools keep accepting **names**; MCP resolves name → UUID through the
  backend `resolve` route, so the model's contract is unchanged.
- MCP's RBAC is delegated: backend decides whether the acting member may
  create/cancel/delete. MCP stops re-implementing `role not in ("admin",
  "owner")` checks.
- The MCP money tools (member, balance, expense, settlement, transfer)
  contain HTTP calls and nothing else — no SQL, no `select(`, no ORM.

## Files

| File | Change |
|------|--------|
| `mcp/app/backend.py` | new — the HTTP client: base URL, service key, error → envelope mapping, tenant/member headers |
| `mcp/app/tools/_response.py` | unchanged — the envelope MCP already returns |
| `mcp/app/tools/member_tools.py` | HTTP: list / add / update / remove / get_balance |
| `mcp/app/tools/expense_tools.py` | HTTP: validate / create / multi-line / detail / list / update / update-payer / close / cancel / delete / reopen |
| `mcp/app/tools/settlement_tools.py` | HTTP: debt pairs / simplified / summary / settle-all / bulk-create / confirm / cancel / list |
| `mcp/app/tools/transfer_tools.py` | HTTP: create / update / list / delete |
| `mcp/app/tools/payment_tools.py` | HTTP: bank QR / request-review / approve / reject |
| `mcp/app/main.py` | the tool wrappers keep their signatures; the `get_db()` session plumbing goes away for the ported groups |
| `mcp/tests/test_backend_client.py` | new — client behaviour: headers, error mapping, envelope |
| `mcp/tests/test_member_tools.py` | rewritten against a stubbed backend |
| `mcp/tests/test_expense_tools.py` | rewritten against a stubbed backend |
| `mcp/tests/test_settlement_tools.py` | rewritten against a stubbed backend |

## Steps

1. `mcp/app/backend.py` first, with its own tests, before any tool uses it.
   One `httpx.AsyncClient` per process, reused across calls.
2. Port **members** (5 tools). Smallest group, exercises resolve + RBAC
   delegation + the archived filter.
3. Port **expenses** (11 tools) — the biggest group and the one with the
   most divergent behaviour (MCP skips `log_activity`, the outbox and
   settlement-transfer sync; backend does all three, so the port is a
   behaviour *fix*).
4. Port **settlements** (8 tools) and **transfers** (4) and **payments** (4).
5. Only after a group is green on both the MCP unit tests and the live
   scenario suite, delete that group's DB code.

## Validation

- `cd mcp && uv run pytest` — green, with the DB fixtures for the ported
  groups replaced by a stubbed backend.
- Live stack, unchanged agent behaviour:
  `docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml exec -T -w /app agents uv run python scripts/simulate_user_cases.py`
  — compare against the pre-phase baseline; no scenario may change verdict.
- `sentrux check .` — no new violations; `mcp/app/models` shrinks.

## Risk / rollback

- The tool contract is frozen, so a mistake here shows up as a wrong answer
  in the scenario suite, not as a broken tool name.
- Group-by-group means a bad group is one git revert away from green.
- Keep the DB-backed implementation of the not-yet-ported groups alive; the
  two coexist until phase 03 removes them.
