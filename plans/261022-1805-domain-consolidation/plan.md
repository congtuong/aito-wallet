---
title: "Domain consolidation — one owner per business rule, MCP as an HTTP adapter"
description: "Make backend the single owner of domain logic and the ORM, turn the MCP server into a thin HTTP client of backend, split the two frontend hubs, namespace the three Python packages, and make the result machine-checkable with sentrux rules and a CI gate."
type: refactor
priority: P1
effort: 6d
status: in_progress
created: 2026-10-22
branch: main
tags: [architecture, sentrux, mcp, backend, frontend, agents]
---

# Domain consolidation

## Outcome

An AI coding agent can find **one** authoritative implementation of any domain
rule, change it once, and know the change is complete. The sentrux quality
signal is the proxy; duplicate-with-divergence is the hazard.

Concretely:

- **backend owns the domain.** `backend/app/models` and `backend/app/services`
  are the only place a business rule is implemented. No second ORM, no second
  balance formula, no second net-settlement algorithm.
- **MCP is an adapter, not a second backend.** It keeps its 56 `@mcp.tool`
  signatures (the model-visible contract) and delegates to backend over HTTP.
  It has no models, no repositories, no business rules, no direct DB access.
- **frontend has no god files.** `lib/api.ts` (1229 LOC, 93 importers) and
  `lib/types.ts` (792 LOC, 79 importers) become per-domain modules.
- **the three Python services stop colliding.** `app.models.tenant_member`
  currently means three different files in three services; each service gets a
  distinct package name.
- **the structure is enforced.** `.sentrux/rules.toml` + a CI gate make the
  boundaries checkable, not conventional.

## Evidence (measured, not assumed)

| Signal | Value |
|---|---|
| Repo quality signal | **5058**/10000 — bottleneck acyclicity (3333), then modularity (4590) |
| Per service | mcp/app **6834**, frontend **5944**, agents/app **5430**, backend/app **5250** |
| Triplicated ORM | `backend/app/models` 18 files, `agents/app/models` 16, `mcp/app/models` 14 — same tables, different columns |
| Column drift | `tenant_members`: backend 12 / agents 12 / **mcp 7** (no `archived_at`, `auth_version`, `pin_hash`, `pin_disabled_at`) |
| Logic copies | settlement math in **3** places, balance calc in **2**, split calc in **2** |
| Package collision | all three services use top-level `app` → **26 module names collide, 40 files absorbed** at repo scope |
| Frontend hubs | `lib/api.ts` 1229 LOC / 93 importers; `lib/types.ts` 792 / 79 — 13 duplicate implementation pairs, 8 orphans (1273 LOC) |
| Coverage | 456 of 833 source files untested; frontend's 9 largest files (8779 LOC) have zero direct tests |
| Tool drift | 56 tools → 46 reachable; `get_chat_history` is in `READ_ONLY_TOOLS` + the prompt but **no such tool exists** |

Divergences that are already live, not hypothetical:

- `mcp/app/services/balance.py` sums `Transfer.amount` and excludes
  `partially_paid`; `backend/app/services/members/balance.py` sums
  `amount - paid_amount` and **includes** it. Same column, two formulas.
- MCP's `tenant_member` has no `archived_at`, so MCP's member list returns
  members the web UI hides. Backend filters archived by default.
- MCP `add_member` writes `user_id=NULL` with no `pin_hash`; backend rejects
  `user_id=None` ("user_id is required") and ghost login needs `pin_hash`.
  **An agent-added member cannot authenticate.**
- MCP `remove_member` hard-deletes the row; backend soft-archives.
- MCP writes skip `log_activity` and `NotificationOutbox` entirely, and
  create-without-close creates no settlement transfers — an agent-created
  expense leaves different DB state than a UI-created one.
- Frontend `getTransferStatusColor`: `pending` → `bg-accent/10` in
  `FinanceTabViews.tsx` vs `bg-amber-500/10` in `CashOutDetailPanel.tsx`;
  `completed` → `bg-accent` vs `bg-emerald-500`.

## Decisions (taken)

- **MCP stays a service.** Its tools keep their names and parameters; only
  the implementation changes from "SQL against the DB" to "HTTP to backend".
  The model-visible contract, the 43 skill references and the 30 scenarios
  are untouched.
- **Backend gains a service-to-service auth path** (`X-Service-Key` +
  tenant/member headers, or a user JWT). MCP stops trusting its own header
  claims: backend re-validates membership from its own DB, so one place owns
  authz.
- **Name-based tool arguments survive.** MCP resolves names → UUIDs through a
  new backend endpoint, so the model keeps the ergonomic contract it was
  trained on.
- **MCP-only capabilities become backend endpoints** rather than MCP-local
  logic — validation, reopen, settlement cancel, transfer update, member
  create, name resolution.
- **Backend semantics win** on the four conflicts: member removal archives
  (not deletes), member creation yields a usable ghost + PIN, settlement
  batches update in place (never cancel-and-recreate), expense lists paginate.
- **The package rename runs last**, after the in-flight eval-harness work
  lands, because it rewrites imports in the files that work touches.

## Phases

| Phase | File | Scope |
|---|---|---|
| 01 | [phase-01-backend-service-api.md](./phase-01-backend-service-api.md) | **done** — backend gains the service-auth path, the actor-resolution endpoint and the 6 missing capabilities; MCP keeps working unchanged |
| 02 | [phase-02-mcp-http-core.md](./phase-02-mcp-http-core.md) | MCP HTTP client core + member/expense/settlement tool groups ported; MCP DB access shrinks |
| 03 | [phase-03-mcp-http-rest.md](./phase-03-mcp-http-rest.md) | remaining tool groups (transfer/payment/recurring/event/note/notification/report/activity); MCP drops models, repositories, services and all direct DB access |
| 04 | [phase-04-frontend-hubs.md](./phase-04-frontend-hubs.md) | `lib/api.ts` + `lib/types.ts` split per domain; orphans deleted; duplicate helpers converged; hub tests added |
| 05 | [phase-05-package-namespaces.md](./phase-05-package-namespaces.md) | **partly done** — package rename done (`backend/courtpay`, `mcp/courtpay_mcp`, `agents/courtpay_agents`); rules file rewritten for the new layout (12 rules, passing). Still open: dropping the duplicated agents models, the committed baseline, and the CI gate |
| 06 | [phase-06-agent-docs.md](./phase-06-agent-docs.md) | AGENTS.md for `agents/`, `mcp/` and the 28 dense dirs; docs updated; final measurement |

Report: [plans/reports/agent-261022-1805-domain-consolidation.md](../reports/agent-261022-1805-domain-consolidation.md)

## Non-goals

- No product behaviour change for end users, except where a divergence is
  explicitly resolved in favour of backend semantics (listed above).
- No schema change, no migration, no new table.
- No change to the assistant's prompt, routing, module skills or the eval
  harness that is in flight.
- No new infrastructure: no message bus, no second database, no ORM change.
- Not chasing a sentrux number as an end in itself.

## Acceptance criteria

| Criterion | Evidence |
|---|---|
| One implementation per domain rule | grep: balance formula, net settlement, split calculation, member create/remove each appear in one package only |
| One ORM owner | `mcp/app/models` and `mcp/app/repositories` are gone; `agents/app/models` holds only agent-owned tables |
| MCP has no business logic | `mcp/app/tools/*` contain HTTP calls only; no SQL, no `select(`, no `mapped_column` |
| MCP cannot drift | backend owns the member list, the archived filter, the RBAC check and the activity log |
| No frontend god files | `lib/api.ts` and `lib/types.ts` split per domain; every component imports a domain module, not a hub |
| No duplicate helpers | one `formatVnd`, one `getMemberName`, one `getTransferStatusColor`, one request wrapper |
| No orphans | every source file is imported by ≥1 non-test file (checked by script) |
| Tool surface honest | every catalog tool reachable from a skill or the fallback; no phantom name in `READ_ONLY_TOOLS` |
| Boundaries enforced | `sentrux check` passes on a committed `.sentrux/rules.toml`; `sentrux gate` runs in CI |
| Quality signal up | repo signal ≥ 6200 and `acyclicity` raw = 0 at repo scope |
| Tests cover the moved logic | the duplicated logic's tests live with the surviving module |

## Risks

- **MCP migration is the big-bang risk.** Mitigation: group-by-group, each
  group gated by its own tests and by the 30-scenario suite; the old
  DB-backed implementation is deleted only after its group's HTTP path is
  green.
- **Auth gap.** Backend today only accepts user/ghost JWTs; the Telegram path
  carries no JWT. Mitigation: the internal service key is the only new trust
  edge and backend re-validates every membership claim.
- **Latency.** MCP now pays an HTTP hop per tool call. Mitigation: keep one
  `httpx.AsyncClient` per process; measure with `agents/scripts/measure_chat_latency.py`.
- **Behaviour drift on the four semantic conflicts.** Mitigation: each is
  written down above and covered by an explicit test.
- **The rename collides with in-flight work** in `agents/app/agent/**`.
  Mitigation: it is the last phase, and it only rewrites import lines.
