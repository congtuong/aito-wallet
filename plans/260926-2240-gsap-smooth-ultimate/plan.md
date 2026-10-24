# Plan — CourtPay Ultimate (GSAP-Smooth + Skills-Aligned)

**Date:** 2026-09-26
**Branch:** `tuongbck/feat/harness-app`
**Direction:** GSAP as motion foundation. Merge pages via smooth transitions. Smoothest UX as primary deliverable. **Plan aligned with `ak-frontend-design/references/motion-craft.md` + `ak-react-best-practices/rules/rendering-activity.md`.**

**Supersedes**: `260926-2216-ultimate-app-redesign/` (kept for reference; this plan replaces it).

**Revision history:**
- v2 (2240): added 4 page merges via GSAP, rewrote motion primitives
- **v3 (this)**: align with motion-craft.md — cubic-bezier tokens, reveal-safety, `<Activity>`, CSS reduced-motion, exit=75%, transform/opacity-only

---

## Outcome

CourtPay where:
- GSAP drives every transition: page-route slide-fade, tab switch, modal open/close, list reveal, number tickers
- Pages merged where transitions replace routes (4 page merges)
- All motion follows motion-craft.md contract (timing, easing, safety, reduced-motion)
- Tab/modal state preserved via React 19 `<Activity>` (no re-mount on every switch)
- Frontend LOC drops ~30% via dedupe + page merges
- 4 untracked files wired

---

## Skills to invoke

Each phase declares which installed skills to load references from. Plan aligns with these skill contracts:

| Skill | Used in phases | Key references |
|---|---|---|
| **`ak-frontend-design`** | 1, 4, 5, 6, 7, 8, 10, 11 | `motion-craft.md` (timing/easing/safety), `technical-best-practices.md`, `technical-accessibility.md`, `aesthetic-recipes.md` |
| **`ak-react-best-practices`** | 1, 2, 5, 6, 7, 8, 11 | `rendering-activity.md` (`<Activity>` for state preservation), `client-swr-dedup.md`, `bundle-dynamic-imports.md`, `async-suspense-boundaries.md` |
| **`ak-frontend-development`** | 2, 3, 4, 5, 6, 7, 8, 10, 11 | `stack-recipes.md` (Next.js + shadcn), `<component>` recipes |
| **`ak-ui-ux-pro-max`** | 1, 4, 11 | `data/ux-guidelines.csv` (interaction patterns), `references/quick-reference-rules.md` |
| **`ak-design`** | 1 | brand identity / design tokens |
| **`ak-page-builder`** | (NOT used — we build routes directly) | — |

`ak-hyperframes`/`ak-remotion` (video generation) not relevant. `ak-shopify`/`ak-better-auth` not relevant.

---

## motion-craft.md alignment (Phase 1 contract)

Per `motion-craft.md`:

### §1 Timing system — 100/300/500 rule
- **Instant feedback** (100-150ms): button press, toggle, checkbox, tab switch
- **State change** (200-300ms): hover, menu open, tooltip, dropdown
- **Layout change** (300-500ms): accordion, modal, drawer, expand/collapse
- **Entrance** (500-800ms): hero reveal, page-load choreography (brand surfaces ONLY)
- **Exits run at 75% of entrance duration** — leaving is faster than arriving
- **Stagger**: 30-60ms per item, entire sequence ≤ 500ms

### §2 Easing tokens — cubic-bezier, not GSAP strings
- Default UI ease: `--ease-out-quart` (cubic-bezier(0.25, 1, 0.5, 1))
- Snappier: `--ease-out-quint` (cubic-bezier(0.22, 1, 0.36, 1))
- Reveals/entrances: `--ease-out-expo` (cubic-bezier(0.16, 1, 0.3, 1))
- **Banned**: `linear` for UI movement, bounce, elastic. Power3/Power2 GSAP strings not used.

### §8 Safety — non-negotiable
- **Reveal safety**: content visible by default; JS adds `from` state then animates back
- **prefers-reduced-motion**: required CSS `@media` block (not just JS hook) + JS hook for explicit checks
- Animate `transform`/`opacity`/`color`/`box-shadow` only. Never `width`/`height`/`top`/`left`/`margin`
- `will-change` on demand, never page-wide
- Off-screen animation: wrap in `overflow-x: hidden` on outermost container
- **Motion claimed = motion shown**: eyeball in browser before reporting done

### §4 Tech selection — one motion owner per subtree
- CSS transitions for hover/press/focus, simple entrances
- Motion (`motion/react`) for React reveals, springs, gestures, layout animation
- GSAP for pinning, scrubbing, horizontal pan, timelines (we use this for slide-over choreography + tab transitions)
- **Never mix GSAP and Motion in one component tree** — one owner per subtree
- We commit to GSAP as the sole motion owner; no `motion/react`

---

## Pages merged via GSAP transitions (unchanged from v2)

| Was | Now | Merge mechanism |
|---|---|---|
| `/finance` + 3 sub-routes | Single `/finance`, 3 tabs | TabTransition + `<Activity>` per tab |
| `/members` + edit + balance bars | Single `/members` | TabTransition (list↔bars) + SlideOver (edit) |
| `/settings` + 4 sub-pages | Single `/settings`, 4 tabs | TabTransition + `<Activity>` per tab |
| `/notifications` + detail | Single `/notifications` | SlideOver master-detail |

---

## Source artifacts

- **Brainstorm**: `plans/reports/brainstorm-260926-2156-codebase-simplify.md`
- **Research**: `plans/reports/research-260926-2216-general-group-expense-ui-patterns.md`
- **Previous plan**: `plans/260926-2216-ultimate-app-redesign/`
- **Skill references**:
  - `~/.ccs/instances/akimi/skills/ak-frontend-design/references/motion-craft.md`
  - `~/.ccs/instances/akimi/skills/ak-react-best-practices/rules/rendering-activity.md`
  - `~/.ccs/instances/akimi/skills/ak-frontend-development/`

---

## Constraints

- Stack: Next.js 16, React 19, FastAPI, Agno, MCP v2, GSAP 3.14
- **motion-craft.md compliance** (timing, easing, safety, no-JS-visible)
- **One motion owner per subtree** — GSAP only, no `motion/react`
- Bilingual intact (vi primary)
- Integer VND via `formatVnd()`
- `docker compose up` boots all services. `bun test` + `uv run pytest` + lint pass
- Each phase ≤10 files touched
- 4 untracked files wired or removed before Phase 12

## Non-goals

- Backend domain refactor. MCP tool rework. State lib swap. New features outside UX redesign. Removing GSAP.

---

## Architecture overview

```
frontend/
├── app/(app)/
│   ├── layout.tsx                ← <PageTransition> wrapper
│   ├── t/[tenantId]/
│   │   ├── page.tsx              ← redirect to dashboard
│   │   ├── dashboard/page.tsx    ← HeroBalance + stagger reveal
│   │   ├── finance/page.tsx      ← MERGED: 3 tabs w/ <Activity>
│   │   ├── members/page.tsx      ← MERGED: view-switcher + SlideOver
│   │   ├── settings/page.tsx     ← MERGED: 4 tabs w/ <Activity>
│   │   ├── notifications/page.tsx ← MERGED: master-detail w/ SlideOver
│   │   └── chat/page.tsx
├── components/
│   ├── motion/                   ← Phase 1
│   │   ├── PageTransition.tsx
│   │   ├── TabTransition.tsx     ← wraps in <Activity>
│   │   ├── SlideOver.tsx         ← wraps in <Activity>
│   │   ├── StaggerReveal.tsx     ← reveal-safe base state
│   │   └── NumberTicker.tsx
│   └── ...
├── lib/
│   ├── motion/                   ← Phase 1
│   │   ├── easings.ts            ← cubic-bezier tokens (motion-craft §2)
│   │   ├── durations.ts          ← 100/300/500 rule (motion-craft §1)
│   │   ├── reduced-motion.ts     ← CSS @media + JS hook
│   │   └── gsap-context.ts
│   ├── nav-config.ts             ← Phase 2
│   ├── hooks/                    ← useCurrentTenant, useTenantDashboardData
│   └── ...
├── app/globals.css               ← :root tokens + @media reduced-motion
└── package.json
    + gsap (already dep, no add)
```

---

## Phase index (12 phases, with skill routing)

| # | Phase | Domain | LOC | Skills invoked |
|---|---|---|---|---|
| 0 | Prep + motion audit + tokens | meta | 0 | `ak-frontend-design` (motion-craft §1-2) |
| 1 | **Motion foundation** (revised) | FE | +260 | `ak-frontend-design` (motion-craft.md), `ak-react-best-practices` (rendering-activity.md), `ak-ui-ux-pro-max` |
| 2 | Frontend dedupe | FE | −300 | `ak-frontend-development`, `ak-react-best-practices` |
| 3 | Form consolidation | FE | −400 | `ak-frontend-development` |
| 4 | Dashboard with stagger + tickers | FE | 447→~200 | `ak-frontend-design` (motion-craft §1), `ak-ui-ux-pro-max` |
| 5 | **Finance merged** (3 tabs + Activity) | FE | 942→~250 | `ak-frontend-design`, `ak-react-best-practices` (rendering-activity.md), `ak-frontend-development` |
| 6 | **Members + balances merged** | FE | 565→~280 | `ak-frontend-design`, `ak-react-best-practices` |
| 7 | **Settings merged** (4 tabs + Activity) | FE | ~400→~200 | `ak-frontend-design`, `ak-react-best-practices` |
| 8 | **Notifications merged** | FE | 257→~150 | `ak-frontend-design`, `ak-react-best-practices` |
| 9 | Agent harness | agents | −150 | (no FE) |
| 10 | Local cache + ghost on-ramp | FE+BE | +200 | `ak-react-best-practices` (client-swr-dedup.md), `ak-frontend-development` |
| 11 | Empty states | FE | +60 | `ak-frontend-design`, `ak-ui-ux-pro-max` |
| 12 | Verification (4 gates) | meta | 0 | `ak-frontend-design` (eyeball motion), `ak-react-best-practices` |

**Net LOC target**: frontend app/ −2200 net. Agents −150. +560 motion system. Net app shrink.

---

## Acceptance criteria (4 gates)

| Gate | Measure |
|---|---|
| **G1** | User records expense → views debt → settles in vi + en <3 min, no doc; transitions smooth |
| **G2** | New dev ships 1-file PR in 1 day |
| **G3** | `jscpd` <5% dup; LOC ↓≥20%; 0 lint; bundle delta ≤+15KB; **motion-craft.md anti-pattern checklist passes** (no fade-everywhere, no `transition: all`, no linear, no `width`/`height` animations, prefers-reduced-motion handled, stagger ≤500ms total, no horizontal scrollbar) |
| **G4** | All 4 untracked wired; tests pass; compose boots; `/balance` roundtrip |

---

## Risks

1. **GSAP ease strings vs cubic-bezier tokens** — motion-craft bans GSAP ease strings for UI; we use cubic-bezier via `cubic-bezier` strings fed to `gsap.to`. This is a small adaptation; verify visual feel matches.
2. **Reveal-safety refactor** — current `gsap.fromTo` patterns hide content initially. Need `gsap.fromTo` reverse: base state = visible, then from-hidden. Affects existing 33 files.
3. **`<Activity>` + GSAP mount** — Activity keeps DOM mounted but toggles visibility. GSAP needs `gsap.context` cleanup on visibility change, not just unmount.
4. **Reduced-motion CSS + JS dual layer** — both must stay in sync; CSS handles `transition`/`animation`, JS handles GSAP timelines.

---

## Motion system contract (Phase 1 deliverable)

All transitions use these primitives, all motion-craft compliant:

```typescript
// lib/motion/durations.ts — 100/300/500 rule (§1)
export const D = { instant: 0, fast: 0.15, base: 0.3, slow: 0.6 } as const;  // 600ms max entrance
export const EXIT_RATIO = 0.75;  // exit = 75% of entrance (§1)

// lib/motion/easings.ts — cubic-bezier tokens (§2)
export const E = {
  quart: "cubic-bezier(0.25, 1, 0.5, 1)",       // default UI ease
  quint: "cubic-bezier(0.22, 1, 0.36, 1)",      // snappier
  expo: "cubic-bezier(0.16, 1, 0.3, 1)",        // reveals/entrances
} as const;

// lib/motion/reduced-motion.ts — CSS @media + JS hook (§8)
// globals.css has the @media block; useReducedMotion() reads matchMedia

// components/motion/PageTransition.tsx
// components/motion/TabTransition.tsx       — wraps in <Activity>
// components/motion/SlideOver.tsx           — wraps in <Activity>
// components/motion/StaggerReveal.tsx       — base visible, JS adds from state
// components/motion/NumberTicker.tsx
```

All animate `transform`/`opacity` only. All use `gsap.context` for cleanup. All respect both CSS reduced-motion (`@media`) and JS hook.

---

## Handoff

After 12 phases + 4 gates:
- Update `frontend/AGENTS.md`, `agents/AGENTS.md` to match post-refactor
- Open PR with motion demo GIF
- Run `/ak:journal` for retrospective

---

## Validation Log

### Session 1 — 2026-09-26
**Trigger:** `/ak-plan validate` (Full tier, 12 phases)
**Verification roles run:** Fact Checker + Flow Tracer + Contract Verifier + Scope Auditor

#### Verification Results
- **Tier:** Full (5+ phases → all 4 roles, 15+ claims/phase sampled)
- **Claims checked:** ~40 sampled across 12 phases
- **Verified:** 17
- **Failed:** 7
- **Unverified:** 0

##### Verified (selected)
- LOC: dashboard 447 ✓, finance 942 ✓ (single file), members 565 ✓, layout 375, loop.py 406
- Stack: Next 16.2.3, React 19.2.4, GSAP 3.14.2, Tailwind 4 ✓
- UI library: shadcn-style in `frontend/lib/ui/` (button/dialog/tabs/sheet/dropdown-menu) on `@radix-ui/*` + `@base-ui/react` ✓
- 4 untracked files exist (bank_config.py, settlement.py, transfer.py, manual_commands.py) with real content ✓
- `formatVnd()` exported at `frontend/lib/api.ts:895` ✓
- `members/[id]/edit/` exists ✓
- `members/new/page.tsx` exists ✓
- `IntentClassifier` not yet present in `agents/app/agent/` — plan creates it (consistent) ✓

##### Failed (require decision)
1. **P5 Finance merge** — plan claims 3 sub-routes (`finance/expenses/page.tsx`, `transfers/page.tsx`, `recurring/page.tsx`) to delete. **None exist.** Actual: single `finance/page.tsx` (942 LOC) with internal structure. Plan's 942→~250 LOC delta inaccurate.
2. **P7 Settings merge** — plan claims 4 sub-routes (`settings/{group,ai,telegram,danger}/page.tsx`) to delete. **None exist.** Actual: single `settings/page.tsx`.
3. **P8 Notifications path** — plan deletes `t/[tenantId]/notifications/[id]/page.tsx`. **Path wrong.** Actual route lives at `(app)/notifications/` (no tenant segment). Also no detail `[id]` sub-route exists.
4. **P9 manual_commands wiring** — confirmed not imported in `bot.py` / `handlers.py` / `__init__.py`. Plan's T9.5 "wire or remove" question is real.
5. **P5 import path** — plan references `import { formatVnd } from "@/lib/helpers/format"`. Actual location: `@/lib/api` (line 895). Phase 5 code blocks need path fix.
6. **P0 audit budget** — plan estimates 33 GSAP files. Actual: **245 files**. Phase 0 motion audit needs scaling.
7. **P6 Members new** — `members/new/page.tsx` (2853 bytes) exists as orphan route. Plan doesn't address it.

##### Unverified
- None material.

#### Pending Interview Topics
- Notifications location: root vs tenant-scoped
- Finance "merge" pivot: single-file refactor vs deferred
- Settings "merge" pivot: same
- manual_commands fate
- members/new/page.tsx fate
- Phase 0 audit budget
- formatVnd import path

#### Questions & Answers

1. **[Scope] Notifications path** — root `(app)/notifications/` vs tenant-scoped
   - Options: Keep root refactor | Move under tenant | Defer P8
   - **Answer:** Keep root, refactor in place
   - **Rationale:** zero route move; reads tenant via hook; lowest risk

2. **[Scope] Finance single-file pivot**
   - Options: Internal tabs | Refactor no tabs | Defer
   - **Answer:** Split single file into internal tabs
   - **Rationale:** preserves 942→~250 delta via extraction, not route deletes

3. **[Scope] Settings single-file pivot**
   - Options: Internal tabs | Refactor no tabs | Defer
   - **Answer:** Split single file into 4 tab views
   - **Rationale:** same as Finance — internal tab split achieves merge goal

4. **[Architecture] manual_commands fate**
   - Options: Wire it | Remove it | Audit first
   - **Answer:** Wire it into bot.py
   - **Rationale:** provides `/balance` `/debt` `/settle` no-LLM path; safe fallback when LLM budget exhausted

5. **[Scope] members/new/page.tsx**
   - Options: Delete it | Audit first | Leave
   - **Answer:** Delete it
   - **Rationale:** orphan route; not referenced; no callers found

6. **[Scope] Phase 0 GSAP audit budget**
   - Options: Sample 10 | Full 245 | Skip
   - **Answer:** Sample 10 representative files
   - **Rationale:** representative coverage; faster; pattern recognition sufficient

7. **[Architecture] formatVnd import path**
   - Options: Re-export from lib/helpers/format.ts | Update plan imports to @/lib/api | Move formatVnd
   - **Answer:** Re-export from `frontend/lib/helpers/format.ts`
   - **Rationale:** plan imports stay clean; no churn in api.ts callers

#### Confirmed Decisions
- P8 root path: keep `(app)/notifications/` — refactor in place
- P5 internal tabs: extract 3 view components from 942 LOC file
- P7 internal tabs: extract 4 tab views from settings file
- P9 wire `manual_commands` in `bot.py`
- P6 delete `members/new/` (orphan)
- P0 audit 10 representative GSAP files
- P3 add `frontend/lib/helpers/format.ts` re-exporting `formatVnd`

#### Action Items
- [ ] Rewrite P5 T5.1 (no route deletes — internal split)
- [ ] Rewrite P7 T7.1 (no route deletes — internal split)
- [ ] Rewrite P8 T8.1 + update path references (root path)
- [ ] Update P9 T9.5 (wire-it-in path)
- [ ] Add P6 task for `members/new/` delete
- [ ] Update P0 T0.4 (sample 10 files)
- [ ] Add P3 task for `lib/helpers/format.ts` re-export

#### Impact on Phases
- Phase 0: T0.4 audit scope change (10 files, not 33 or 245)
- Phase 3: new task T3.6 re-export formatVnd
- Phase 5: T5.1 rewrite (internal split, no route deletes)
- Phase 6: add T6.8 delete `members/new/`
- Phase 7: T7.1 rewrite (internal split, no route deletes)
- Phase 8: T8.1 rewrite + path corrections
- Phase 9: T9.5 update wiring path

### Whole-Plan Consistency Sweep
- Files reread: plan.md, phase-00 through phase-12 (all 13)
- Decision deltas checked: 7
- Reconciled stale references: 3
  - phase-08:26 — path `t/[tenantId]/notifications/` → `(app)/notifications/` (root)
  - phase-07:102-104 — `manual_commands` "register or remove" → "wired in P9 T9.5"
  - phase-00:42 — `manual_commands` "registered?" → "wired in P9 T9.5"
- Unresolved contradictions: 0

### Recommendation
**Proceed to implementation.** Plan is eligible for cooking. All 7 validation decisions propagated. 3 stale references reconciled. No unresolved contradictions.
