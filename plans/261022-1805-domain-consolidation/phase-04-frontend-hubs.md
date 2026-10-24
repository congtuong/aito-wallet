---
title: "Phase 04 — Frontend hubs split per domain"
status: pending
---

# Phase 04 — Frontend hubs split per domain

## Context

`frontend/lib/api.ts` is 1229 lines with 93 importing files;
`frontend/lib/types.ts` is 792 lines with 79. They are the reason the
frontend's modularity root cause is 0.093 (score 3955) — the worst single
number in the frontend. Inside `api.ts` sit two near-identical request
wrappers (72 and 71 lines, same auth-refresh-retry logic), 22 domain API
namespaces, and a `formatVnd` formatter that has nothing to do with HTTP.
`types.ts` is a flat 19-section mirror of the backend schema.

Around them the frontend has 13 duplicated implementation pairs and 8 orphan
files (1273 LOC) — two of which duplicate live implementations.

## Requirements

- `lib/api.ts` and `lib/types.ts` become per-domain modules
  (`lib/api/members.ts`, `lib/types/cash-out.ts`, …) with a thin
  `lib/api/index.ts` / `lib/types/index.ts` barrel so existing import
  paths keep working and the change stays reviewable.
- The request wrapper exists **once**. `agentsRequest()` and `request()`
  differ only in base URL and log prefix — one function, two base URLs.
- `formatVnd`, `getMemberName` and `getTransferStatusColor` exist **once**
  each, in one obvious place, imported by everyone.
- The 8 orphans are deleted (or, where one is a live implementation that
  should win, adopted — `MemberRow.tsx` and `TransactionHistoryTable.tsx`
  are imported only by their own tests while the live code re-implements
  them).
- The 9 largest frontend files (8779 LOC, 19% of the tree) that have zero
  direct tests get tests: at minimum `lib/api/*` (transport + one domain),
  `lib/types/*` (compile-time coverage is cheap — a type-level test), and
  the request wrapper's refresh/retry behaviour.
- No visual change: the two `getTransferStatusColor` palettes are
  reconciled to the one backend uses (the amber/emerald pair), so the
  pending and completed states look the same everywhere.

## Files

| File | Change |
|------|--------|
| `frontend/lib/api/index.ts` | barrel over the per-domain API modules |
| `frontend/lib/api/http.ts` | the single request wrapper (transport, auth refresh, retry, error mapping) |
| `frontend/lib/api/{auth,tenants,members,payments,cash-outs,notes,transfers,settlements,recurring,notifications,reports,activity,bank-configs,events,agents}.ts` | one module per domain, extracted from `api.ts` |
| `frontend/lib/api.ts` | **deleted** — replaced by `lib/api/index.ts` |
| `frontend/lib/types/{auth,tenant,member,payment,cash-out,transfer,settlement,notification,report,event,ai,bank,telegram,agent}.ts` | one module per domain section |
| `frontend/lib/types.ts` | **deleted** — replaced by `lib/types/index.ts` |
| `frontend/lib/helpers/format.ts` | becomes the canonical `formatVnd`; `api.ts`'s copy goes |
| `frontend/lib/finance-status.ts` | becomes the canonical status → tone/label map |
| `frontend/lib/members.ts` | the canonical `getMemberName` helper |
| `frontend/components/members/MemberRow.tsx` | adopted by `MembersListView.tsx` (or deleted) |
| `frontend/components/transactions/TransactionHistoryTable.tsx` | adopted by the live transfers view (or deleted) |
| `frontend/components/members/DebtListPanel.tsx` | deleted — its own comment says "Phase 08: DebtListPanel removed" |
| `frontend/components/DebtGraph.tsx` | deleted — no importer |
| `frontend/components/finance/SettlementQuickAccess.tsx` | deleted — no importer |
| `frontend/components/forms/index.ts` | deleted — barrel with no importer |
| `frontend/lib/__tests__/api-http.test.ts` | new — transport, refresh, retry, error mapping |
| `frontend/lib/__tests__/api-members.test.ts` | new — one domain end to end |

## Steps

1. Extract `lib/types.ts` first: it is pure data movement, zero runtime
   risk, and it halves the import cost of every later step.
2. Extract the request wrapper into `lib/api/http.ts` and make
   `agentsRequest` a call with a different base URL. Then extract the domain
   namespaces into `lib/api/<domain>.ts`, leaving `lib/api/index.ts` as the
   barrel.
3. Converge the duplicated helpers, one at a time, with the file that owns
   the canonical version named in the plan.
4. Delete the orphans, but first check each: `MemberRow.tsx` and
   `TransactionHistoryTable.tsx` are imported only by their own tests while
   the live code re-implements them — adopt the tested one rather than
   deleting a working component.
5. Reconcile the two status palettes.
6. Add the hub tests.

## Validation

- `cd frontend && bun test` — green, including the new hub tests.
- `cd frontend && bun run lint` — clean.
- `bun run build` — the barrel keeps every existing import path valid, so
  this is a smoke test for the extraction, not a redesign.
- No orphan left: a script asserts every file under `frontend/` is imported
  by at least one non-test file.
- `sentrux check .` — the frontend's modularity root cause improves; the
  rules file constrains `frontend/components` → `frontend/lib/api`.

## Risk / rollback

- The barrel means no import churn across the 93 importing files; the
  change is confined to `frontend/lib/`.
- Type extraction is compile-time only — the build is the test.
- Palette reconciliation is the one user-visible change; it is a bug fix
  (one state, one colour) and is called out in the report.
