# Brainstorm — Codebase Simplify (frontend + agent harness)

**Date:** 2026-09-26
**Branch:** `tuongbck/feat/harness-app`
**Trigger:** User reports frontend hard to use, backend harness bad, wants investigation.

---

## Outcome

Three measurable end states:

1. **Frontend usability**: A new admin can record an expense, view debts, and run a settlement in vi or en in under 3 minutes without docs. No modals trap the user. No duplicated nav.
2. **Onboarding speed**: An unfamiliar dev reads `AGENTS.md`, clones, runs `docker compose up`, and lands a one-file change + PR within 1 working day. Conventions are obvious from folder structure, not tribal.
3. **Agent harness correctness**: `/balance`, `/debt`, `/settle` Telegram commands work without LLM tokens. Confirm detection is i18n-correct (vi + en, no hardcoded strings in hot path). No orphan modules.

---

## Constraints

- **Stack stays**: Next.js 16, React 19, FastAPI, Agno, MCP v2. No new framework deps (no Zustand, no tRPC, no Tailwind plugin swaps).
- **Bilingual intact**: vi primary, en secondary per `frontend/AGENTS.md` §Dependencies.
- **Money formatting**: integer VND via `formatVnd()` only — no float creep.
- **docker compose must boot**: db, backend, frontend, agents, mcp, nginx.
- **Tests must pass**: `bun test` (frontend), `uv run pytest` (backend/agents/mcp).
- **Lint must pass**: `bun run lint`, `ruff check`.
- **Diff size**: surgical — each phase touches ≤10 files. No "while we're here" rewrites.
- **Don't break 4 untracked files** in working tree: `bank_config.py`, `settlement.py`, `transfer.py` (agents models) + `manual_commands.py` (telegram bot). They are wired or will be after this plan.

---

## Non-goals

- Full UI redesign (visual refresh, layout overhaul, theming pass).
- Backend domain model refactor (`backend/app/models/` untouched).
- MCP tool scaffolding rework (16 thin files stay; consolidation is a future phase).
- New features (recurring runner UX, ghost portal v2, etc).
- Adding a state library, router migration, or CSS-in-JS swap.
- Performance optimization beyond what dedupe naturally brings.
- Migration to a different LLM provider or removal of any of the 5 providers in `agents/app/agent/providers/`.

---

## Trade-offs

| Approach | Best case | Worst plausible case | Assumption |
|---|---|---|---|
| **Surgical patch on frontend + harness** (chosen) | 5–10 days, ~30 files touched, low regression risk | Dashboard still 350+ lines after hook extraction; "nope, still ugly" feedback | Worst pain is duplication and orphan code, not architecture |
| Full frontend rewrite | Beautiful UI, clean data layer | 6+ weeks, feature parity regression, blocks all dev | User wants UX quality over speed |
| Pure harness rewrite | Clean agent runtime | 4+ weeks, breaks in-flight manual_commands + A-Mem | Harness has time bombs that need surgery not transplant |

**Why surgical wins**: user complaint scopes overlap but prioritize "hard to use" (frontend) and "agent unreliable" (confirm detection + orphan manual_commands). Both are surgical targets. Full rewrites over-deliver and risk regressing working flows. A surgical pass that hits the 5–10% of code causing 80% of friction is faster, safer, and verifiable against the 4 acceptance gates.

**Cost of switching later**: if surgical pass leaves the dashboard still 350 lines, the rewrite cost is unchanged (we'd still need a full data-layer extraction). But we buy back the time-to-fix by parallelizing surgical now + planning rewrite later.

---

## Better approaches

None — recommended direction matches user request. Surgical fix is the only path that satisfies all 4 acceptance gates within a reasonable window without regressing in-flight work (4 untracked files, recent MCP v2 migration, A-Mem foundation just landed).

---

## Investigation findings (evidence)

### Frontend (`/frontend`)

**Largest files (LOC)**:
- `app/(app)/t/[tenantId]/finance/page.tsx` — 942
- `app/(app)/t/[tenantId]/members/page.tsx` — 565
- `components/CopilotSidePanel.tsx` — 541
- `app/(app)/guide/page.tsx` — 478
- `app/(app)/t/[tenantId]/dashboard/page.tsx` — 447
- `app/(app)/layout.tsx` — 375
- `components/CashOutForm.tsx` — 377
- `components/LineItemsForm.tsx` — 374

**Hard-to-use signals observed**:
1. **Nav duplicated 3x**: `AppSidebar.tsx:66-76`, `(app)/layout.tsx:183-209`, plus mobile dropdown at `(app)/layout.tsx:226-345`. Change a label = edit 3 places. If one drifts, ghost bug.
2. **Tenant resolution via regex + useRef flag**: `(app)/layout.tsx:90-133`. `pathname.match(/^\/t\/([^/]+)/)` then manual `getLastTenantId()` storage sync with a ref guard to prevent double-fetch. Should be a hook `useCurrentTenant()`.
3. **Dashboard = data layer + view + animations**: 9 parallel `Promise.allSettled` with hand-rolled `setX` per result. GSAP `useEffect` at lines 167-190 interleave with data fetching.
4. **Loading state = spinner or bouncing trophy**: no skeleton. `(app)/layout.tsx:163-178` shows full-screen block with no progress.
5. **Copilot fragmentation**: 6 components (`CopilotChat`, `CopilotKitBoundary`, `CopilotKitWithAuth`, `CopilotSessionManager`, `CopilotSidePanel`, `DynamicIslandCopilot`) + 4 lib helpers (`copilot-actions`, `copilot-chat-config`, `copilot-panel`, `copilot-session-context`) + 5 renderer components. Two chat surfaces (`CopilotChat` + `CopilotSidePanel`) — unclear which is canonical.
6. **Form duplication**: `CashOutForm`, `LineItemsForm`, `MemberForm`, `RecurringCashOutForm` — likely share patterns (split editor, member picker, amount math) but no shared base.
7. **AGENTS.md warning**: "This is NOT the Next.js you know — read `node_modules/next/dist/docs/` before writing any code". Implies previous agent drift; conventions may not match what's documented.

### Agents (`/agents`)

**Hard-to-use / wrong signals**:
1. **`execution/loop.py`** (407 lines): hardcoded bilingual confirm-rejection strings inline at lines 338-348:
   ```python
   ["yes", "okay", "đồng ý", "dong y", "vâng", "co", "có", "tiếp tục", "tạo giúp"]
   ```
   No locale awareness, no normalization (accents stripped inconsistently), no unit test path.
2. **Over-decomposition**: 5 sub-packages with single-file modules: `evolution/{analyzer,engine,mutator,tracer}`, `execution/{interceptor,loop,planner,reflection,retry,state,types}`, `memory/{members,scheduler,setup}`, `providers/{anthropic,gemini,openai,openrouter,registry,zai}`. New dev must open 7+ files to trace one tool call.
3. **Two auth modules**: `app/auth.py` + `app/auth_context.py` — likely overlap. Single grep confirms (still pending verify).
4. **Orphan-ish file**: `telegram_bot/manual_commands.py` (untracked) — implements `/balance`, `/debt`, `/settle` directly via SQLAlchemy, bypassing LLM. Real code (not stub). Question: is it registered in `bot.py`? (verify pending).
5. **5 LLM providers**: anthropic, gemini, openai, openrouter, zai — all live. No reason any dev should need to know about 4 of them. Likely a "support everything" tax.

### MCP (`/mcp`)

**Not the priority but observed**:
- 16 thin tool files (`mcp/app/tools/`) — 1:1 with backend domains. Boilerplate-heavy.
- 7 model files mirror backend models.
- Recent commit `chore(mcp): migrate to MCP v2 (#9)` — just landed; consolidating now risks breaking it.

### docker / runtime

- 5 services + nginx + db. Compose files exist for `dev`, `prod`, default.
- Frontend port 3000, backend 8000, agents 8001, mcp 8002, nginx 80.

---

## Acceptance criteria (4 gates, all required)

| Gate | Measure | How to verify |
|---|---|---|
| **G1 — User tests one flow end-to-end** | Record expense → view debt → settle, vi + en, no doc lookup | Manual run + screen record, user confirms |
| **G2 — New dev ships a feature in 1 day** | AGENTS.md accurate, conventions obvious, 1-file PR possible | Timeboxed onboarding dry-run with fresh dev or self-review against acceptance checklist |
| **G3 — Coverage/duplication metrics** | `jscpd` duplication <5% (frontend); file count reduction ≥10% in hot paths; ruff + eslint 0 errors | `npx jscpd frontend` + `wc -l` deltas; `bun run lint`; `ruff check` |
| **G4 — No regressions** | All 4 untracked files wired, all tests pass, all services boot, agent smoke test passes | `docker compose up -d` + `bun test` + `uv run pytest` + telegram `/balance` roundtrip |

---

## Proposed surgical phases (handed to ak-plan)

**Phase 0 — Reuse detection**: verify `manual_commands.py` is registered in `bot.py`; verify `app/auth.py` vs `app/auth_context.py` overlap; verify `app/api_keys.py` use. These confirm scope of Phase 3.

**Phase 1 — Frontend dedupe (highest pain)**
- Extract `useCurrentTenant()` hook replacing regex+useRef block
- Extract `useTenantDashboardData()` hook from `dashboard/page.tsx`
- Single source of truth for nav items: `lib/nav-config.ts` consumed by `AppSidebar` + `(app)/layout.tsx` mobile dropdown
- Drop duplicate `CopilotChat` import if `CopilotSidePanel` is canonical; otherwise consolidate into one
- Skeleton loading primitives in `components/ui/skeleton.tsx` for at least dashboard + finance

**Phase 2 — Frontend form base**
- Extract `<SplitEditor>` from `CashOutForm`/`LineItemsForm` (split-strategy + amount math)
- Extract `<MemberPicker>` from `MemberSelector` + form usages
- i18n audit: ensure no hardcoded English strings in non-`lib/i18n` paths

**Phase 3 — Harness correctness**
- Extract `IntentClassifier` from `execution/loop.py:_detect_reply_signal`; move to `app/agent/intent/` with locale-aware normalization + tests
- Resolve `auth.py` vs `auth_context.py` — keep one, delete the other
- Wire `telegram_bot/manual_commands.py` into `bot.py` (or remove if obsolete)
- Move `5 LLM providers` registration behind a single `registry.get_provider(name)` and document that 1-2 are likely enough

**Phase 4 — Verification (gates G1-G4)**
- Run `bun test`, `uv run pytest`, `bun run lint`, `ruff check`
- `npx jscpd frontend/src` baseline vs final
- Manual flow walkthrough: record expense → settle
- Onboarding dry-run: fresh checkout, follow `AGENTS.md`, ship a 1-file PR

**Phase 5 — Docs**
- Update `frontend/AGENTS.md`, `agents/AGENTS.md` (if exists), `lib/AGENTS.md` to match post-refactor structure
- Remove the "This is NOT the Next.js you know" warning if it's no longer accurate, or document what actually changed

---

## Risks & unresolved

1. **Dashboard data layer extraction may pull in unintended changes** if the 9 endpoints have hidden coupling. Mitigation: extract with same `useCallback` shape, no behavior change in phase 1.
2. **`manual_commands.py` may not be wired** — if it is, fine; if not, wiring it adds surface area. Verify before committing to wire.
3. **`auth.py` vs `auth_context.py` may both be used** in different code paths — verify with `grep -r "from app.auth"` before deleting one.
4. **The "Next.js 16 is different" warning** in `frontend/AGENTS.md` may be load-bearing — if it's a hint that conventions changed mid-flight, the dedupe may collide with team conventions not visible in scout. Mitigation: ask user before destructive edits.
5. **In-flight MCP v2 work** just landed (commit 217697f). Don't touch `mcp/app/tools/` in this pass.

---

## Next step

Hand off to `ak-plan` with this contract. Plan dir: `/media/congtuong/D/personal/badminton_management/plans/260926-2156-codebase-simplify/`.
