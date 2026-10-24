# Plan — CourtPay Ultimate App Redesign

**Date:** 2026-09-26
**Branch:** `tuongbck/feat/harness-app`
**Scope:** Frontend redesign + backend harness consolidation. "Ultimate version" of CourtPay.

---

## Outcome

A polished, compact, friendly CourtPay where:
- A new admin can record expense → view debt → settle in vi or en in under 3 minutes without docs
- A fresh dev clones, runs compose, ships a 1-file PR in 1 day
- Agent harness is correct: `/balance`, `/debt`, `/settle` work without LLM tokens; confirm detection i18n-correct
- Frontend LOC drops ~30% via dedupe; dashboard ships Linear-style density
- 4 untracked files (`bank_config.py`, `settlement.py`, `transfer.py`, `manual_commands.py`) wired or removed

---

## Source artifacts (do not redo)

- **Brainstorm contract**: `/media/congtuong/D/personal/badminton_management/plans/reports/brainstorm-260926-2156-codebase-simplify.md`
- **UI research (badminton)**: `/media/congtuong/D/personal/badminton_management/plans/reports/research-260926-2200-compact-finance-ui-patterns.md`
- **UI research (general group expense — supersedes)**: `/media/congtuong/D/personal/badminton_management/plans/reports/research-260926-2216-general-group-expense-ui-patterns.md`

---

## Constraints

- Stack stays: Next.js 16, React 19, FastAPI, Agno, MCP v2. No new deps without explicit user approval.
- Bilingual intact (vi primary per `frontend/AGENTS.md`).
- Integer VND via `formatVnd()` only.
- `docker compose up` boots all services. `bun test` + `uv run pytest` + lint pass.
- Each phase ≤10 files touched. Surgical diffs.
- 4 untracked files wired or removed before Phase 11.

## Non-goals

- Full backend domain model refactor. MCP tool scaffold rework (just landed MCP v2). New features outside UX redesign. State lib swap. Performance tuning beyond density.

---

## Architecture overview

```
CourtPay runtime
├── frontend (Next.js 16 + React 19 + TS + Tailwind 4 + GSAP + Radix/Base UI + CopilotKit)
│   ├── app/(auth)        login/register/forgot/reset
│   ├── app/(app)         authenticated tenant app shell
│   │   ├── layout.tsx        providers + sidebar + nav (deduped)
│   │   ├── t/[tenantId]/     dashboard / finance (3-tab) / members / settings
│   │   └── init / join / profile / guide / notifications
│   ├── app/(public)      ghost-member share portal
│   ├── components/
│   │   ├── ui/           base primitives (skeleton added in P1)
│   │   ├── dashboard/    MyPositionCard, ActionQueue, etc.
│   │   ├── finance/      RecurringTab, SettleTab
│   │   ├── copilot/      renderers (consolidated in P2)
│   │   └── ...
│   └── lib/
│       ├── api.ts        typed wrappers
│       ├── nav-config.ts (NEW in P2)
│       ├── hooks/        useCurrentTenant, useTenantDashboardData (NEW in P2)
│       ├── i18n/         en + vi
│       └── storage.ts    local persistence (extended in P8)
├── backend (FastAPI)
│   ├── app/main.py       CORS, router registration
│   ├── app/auth/         JWT, password hashing
│   ├── app/shared/       repository, deps, activity log
│   ├── app/models/       User, Tenant, TenantMember, Payment, CashOut, Transfer, Settlement, ...
│   └── app/services/     domain-oriented
├── agents (FastAPI + Agno runtime)
│   ├── app/agent/
│   │   ├── execution/    loop, planner, retry, reflection, state (P7: extract IntentClassifier)
│   │   ├── evolution/    analyzer, engine, mutator, tracer
│   │   ├── memory/       A-Mem foundation, scheduler, members
│   │   ├── providers/    anthropic, gemini, openai, openrouter, zai
│   │   └── agui/         AGUI surface
│   ├── app/telegram_bot/ bot, handlers, manual_commands (P7: wire), auth, vietqr
│   └── app/routers/      chat, profile, api_keys, telegram
└── mcp (MCP v2)
    ├── app/tools/        16 thin tool files (DO NOT TOUCH in this plan)
    ├── app/repositories/ data access
    ├── app/services/     balance
    └── app/models/       mirrors backend (DO NOT TOUCH)
```

---

## Phase index

| # | Phase | Domain | LOC delta | Verification |
|---|---|---|---|---|
| 0 | Prep & housekeeping | meta | 0 | Branch + .agents dir + design tokens stub |
| 1 | Typography + density tokens | FE | ~50 | `bun run build` passes; visual diff |
| 2 | Frontend dedupe (hooks, nav config, copilot) | FE | −300 | Tests pass; nav-config consumed by 3 sites |
| 3 | Form consolidation (SplitEditor, MemberPicker) | FE | −400 | Tests pass; 4 forms share base |
| 4 | Dashboard pilot (3-up actions + dense stats + pending list) | FE | dashboard 447→~200 | Tests pass; user flow test |
| 5 | Finance page (3-tab group detail + temporal grouping) | FE | finance 942→~300 | Tests pass; user flow test |
| 6 | Members + balances (bidirectional bars + suggested payments) | FE | members 565→~200 | Tests pass; visual diff |
| 7 | Agent harness (IntentClassifier, auth dedup, manual_commands wire) | agents | −150 | Tests pass; `/balance` roundtrip |
| 8 | Local cache + offline-first (lib/context/storage extension) | FE | +80 | Tests pass; cache hit verified |
| 9 | Ghost/invite-code on-ramp | FE+BE | +120 | Tests pass; join flow works |
| 10 | Empty states with dual CTA (all list views) | FE | +60 | All list views audited |
| 11 | Verification (4 gates) | meta | 0 | All gates green |

**Total LOC delta target**: frontend app/ −1700 net, agents −150 net, +310 design system / new copy. Net app shrink.

---

## Acceptance criteria (4 gates)

| Gate | Measure | Verify by |
|---|---|---|
| **G1** | User records expense → views debt → settles in vi + en in <3 min, no doc | Manual run, user sign-off |
| **G2** | New dev ships 1-file PR in 1 day | Onboarding dry-run |
| **G3** | `jscpd` frontend <5% dup; LOC reduced ≥15% in hot paths; 0 lint errors | `npx jscpd frontend` + `wc -l` delta + `bun run lint` + `ruff check` |
| **G4** | All 4 untracked files wired; all tests pass; compose boots; agent `/balance` roundtrip | `docker compose up -d` + `bun test` + `uv run pytest` + telegram roundtrip |

---

## Risks

1. **Phase 1 typography** may collide with existing component styles — mitigate by using CSS variables + careful audit
2. **Phase 2 dedupe** may extract wrong abstraction — mitigate by keeping same behavior in extract, validate via existing tests
3. **Phase 7 manual_commands** may not be wired in `bot.py` — verify before wiring (Phase 0 check)
4. **Phase 4 dashboard rewrite** is highest user-visibility — pilot behind feature flag if risk too high
5. **MCP v2 just landed** — do not touch `mcp/app/tools/`

---

## Handoff

After all 11 phases complete and 4 gates green:
- Update `frontend/AGENTS.md`, `agents/AGENTS.md` to match post-refactor structure
- Remove the "This is NOT the Next.js you know" warning if obsolete, or document what changed
- Open PR with summary
- Run `/ak:journal` for retrospective entry
