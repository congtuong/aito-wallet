# UI/UX Redesign — Phase Plan — 2026-09-29

Inputs: `audit.md`, `design-system.md`. Branch: `tuongbck/feat/harness-app`.
Mode: TDD-first, GSAP-only motion, semantic tokens, no new deps.

---

## Wave 1 — Foundation (tokens, font, primitives)

**Outcome:** all design tokens land; font actually loads; primitives (Button/Card/Input/Select/Table/Dialog/SidePanel) accept the new variants and run axe-clean. No component page touched yet.

**Files:**
- `app/globals.css` — full token rewrite per `design-system.md §1`
- `app/layout.tsx` — `next/font/google` for Outfit + variable binding
- `components.json` — confirm base-nova, alias paths
- `lib/utils.ts` — no change; verify `cn()` works with new tokens
- `components/ui/button.tsx` — add `primary-glow`, `accent`, `soft` variants; tests
- `components/ui/card.tsx` — add `variant` prop (default/glass/elevated/glow-primary/glow-accent); tests
- `components/ui/input.tsx`, `select.tsx`, `table.tsx` — visual align to new tokens; tests
- `components/ui/dialog.tsx` — motion hookup via GSAP tokens (reuse SlideOver pattern); tests
- `components/ui/side-panel.tsx` — variant prop (`solid|glass`); tests already exist
- `components/ui/sheet.tsx` — **deprecate** (mark file `// @deprecated — use SidePanel`); plan removal W3
- `components/ui/badge.tsx` — color variants (success/warning/info); tests
- `components/motion/TabTransition.tsx` — `role="tabpanel"` + `aria-labelledby`; tests
- `lib/motion/tokens.ts` — add `PRESS`, `MAGNETIC`, `GLOW_PULSE` constants
- `app/(app)/layout.tsx` — skip-link + `<main id="main">`
- `app/(public)/layout.tsx` — `<main id="main">`
- `app/layout.tsx` — `<a href="#main">` skip-link
- `app/(app)/AGENTS.md` — reconcile route list with current filesystem (drop dead refs, add actual routes)

**Acceptance:**
- `bun run lint` clean
- `bun test --watch=false` passes (existing + new tests)
- `bun run build` green
- axe smoke on `<Button>`/`<Card>`/`<Input>`/`<Dialog>` zero violations
- Snapshot tests for each variant
- Charter: all GSAP calls in primitives use `E.*` + `D.*` tokens (lint guard)

**Risk:** layout shift on font swap. Mitigation: `display: swap` + `--font-outfit` fallback to system-ui.

---

## Wave 2 — Shell + Dashboard

**Outcome:** sidebar, header popover, dashboard hero look new. GSAP usage in 6 pages migrated from raw `power2/3.out` strings to `E.*` tokens. `onboard` + `chat` get proper cleanup.

**Files:**
- `components/AppSidebar.tsx` — migrate `power2.out` → `E.quart`; replace raw slate/bg-white with semantic tokens; `rounded-[2rem]` → `rounded-2xl`; add active-state glow via `--shadow-glow-primary`; tests
- `components/NotificationPopover.tsx` — semantic tokens, motion tokens, a11y (aria-live on count); tests
- `components/QuickActionOverlay.tsx` — same migration; tests
- `components/CopilotSidePanel.tsx` — same migration; tests
- `components/DynamicIslandCopilot.tsx` — same; tests
- `components/CopilotKitBoundary.tsx` — error boundary wraps with `<EmptyState variant="error">`
- `app/(app)/t/[tenantId]/dashboard/page.tsx` — hero with `<Card variant="glass">` + NumberTicker; migrate ease; tests
- `components/dashboard/ActionQueue.tsx` — semantic tokens, tests
- `components/dashboard/MyPositionCard.tsx` — semantic, tests
- `components/dashboard/QuickActionsCard.tsx` — semantic, tests
- `components/dashboard/ThisMonthStats.tsx` — semantic + NumberTicker, tests
- `components/dashboard/DashboardCharts.tsx` — bind chart colors to `--chart-1..5`
- `app/(app)/profile/page.tsx` — migrate `power2.out` → `E.quart`; tests (currently untested)
- `app/(app)/onboard/page.tsx` — wrap animation in `useGsapContext` (add cleanup); tests
- `app/(app)/chat/page.tsx` — same; tests
- `app/(app)/notifications/page.tsx` — migrate ease; semantic tokens; tests

**Acceptance:**
- All touched files have tests
- `bun run lint && bun test && bun run build` green
- axe-clean on shell + dashboard
- Visual diff: sidebar/nav active state shows `--shadow-glow-primary`; dashboard hero has glass card + animated number

**Risk:** motion regressions on Shell. Mitigation: keep duration tokens; smoke-test manually.

---

## Wave 3 — Data surfaces

**Outcome:** finance, members, calendar, settings all use semantic tokens + motion tokens. SidePanel/Sidebar fragmentation consolidated.

**Files:**
- `components/finance/SettleTab.tsx` — semantic + GSAP tokens; tests
- `components/finance/*` (ActivityTab, RecurringTab, FinanceSummary, FinanceTabs) — same
- `components/events/EventsCalendar.tsx` — same; tests
- `components/events/DayPanel.tsx` — same; already has viewDate fix from prior session; tests
- `components/events/EventModal.tsx` — replace custom dialog with `<Dialog>` primitive; tests
- `components/events/ConvertEventDialog.tsx`, `SubscribeIcalDialog.tsx` — semantic; tests
- `components/members/MembersListView.tsx` — semantic; tests
- `components/members/MembersBalancesView.tsx` — semantic; tests
- `components/members/MemberDetailSidePanel.tsx` — already created; verify tests
- `components/members/MemberEditForm.tsx` — semantic; tests
- `components/members/MemberListToolbar.tsx` — semantic; tests
- `components/members/DebtListPanel.tsx` — semantic; tests
- `components/members/MergeMemberDialog.tsx` — semantic; tests
- `components/members/ArchiveSidePanel.tsx` — semantic; tests
- `components/members/GhostBadge.tsx` vs `components/ghost/QuickSignUpCard.tsx` — consolidate intent (GhostBadge stays; QuickSignUpCard only on ghost portal)
- `components/cash-out/CashOutDetailPanel.tsx` — semantic; tests
- `components/transactions/*` QR modules — consolidate to one `<QrCard>` primitive; tests
- `components/settings/group/*`, `settings/profile/*` — semantic; tests
- `components/settings/CollapsibleSettingCard.tsx` — semantic; tests
- `app/(app)/t/[tenantId]/finance/page.tsx` — migrate `power3.out`; tests
- `app/(app)/t/[tenantId]/members/page.tsx` — migrate `power3.out`; tests
- `app/(app)/t/[tenantId]/members/new/page.tsx` — migrate; tests
- `app/(app)/t/[tenantId]/calendar/page.tsx` — semantic; tests
- `app/(app)/t/[tenantId]/activity/page.tsx` — semantic; tests
- `app/(app)/t/[tenantId]/settings/page.tsx` — migrate; tests

**Acceptance:**
- All pages have tests
- `bun run lint && bun test && bun run build` green
- axe-clean on each data surface
- All `power2/3.out` strings gone from frontend

**Risk:** big-bang surface. Mitigation: do per-domain (finance → calendar → members → settings → cash-out) with green between.

---

## Wave 4 — Ghost portal + Landing + Onboarding

**Outcome:** public-facing surfaces match the new system. Landing hero gets refreshed identity. Onboarding wizard motion-cleaned.

**Files:**
- `app/(public)/t/[tenantId]/share/page.tsx` — semantic; verify GSAP timeline uses tokens; tests
- `app/(public)/t/[tenantId]/share/dashboard/page.tsx` — semantic; tests
- `app/(public)/t/[tenantId]/share/events/[id]/page.tsx` — semantic; tests
- `components/ghost/QuickSignUpCard.tsx` — semantic; tests
- `components/landing/LandingView.tsx` — preserve ScrollTrigger but tame; semantic tokens; tests
- `app/(app)/guide/page.tsx` — drop `elastic.out` (banned); semantic; tests
- `app/(app)/init/page.tsx` — semantic; tests
- `app/(auth)/login/page.tsx`, `register/page.tsx`, `forgot-password/page.tsx`, `reset-password/page.tsx` — semantic; tests
- `app/(app)/page.tsx` (root) — semantic; tests

**Acceptance:**
- Public + auth surfaces all have tests
- ScrollTrigger remains only on Landing; duration tokens applied
- axe-clean

---

## Wave 5 — Verification & polish

**Outcome:** ship-ready.

**Files:**
- All test coverage gaps from `audit.md §3` closed
- `app/error.tsx`, `app/(app)/error.tsx`, `app/(public)/error.tsx`, `app/(auth)/error.tsx` — added with `<EmptyState variant="error">` + retry
- `app/loading.tsx` per route group
- `app/not-found.tsx` global
- Playwright smoke for: auth flow, share portal entry, finance tab switch, settle action, calendar day-panel open, member detail side panel
- `@axe-core/playwright` runs on each smoke
- Lighthouse run (perf/a11y/best-practices/seo) > 90
- Anti-slop pass via `/ai-slop-cleaner` on changed files

**Acceptance:**
- `bun run lint && bun test && bun run build` green
- Playwright smoke all pass
- axe zero violations
- Lighthouse ≥ 90 across all categories
- No raw `bg-slate-*`, `bg-emerald-*` (outside accent), `rounded-[*]`, `shadow-[*]`, `power\d.out`, `elastic`, `bounce` outside `lib/motion/`

---

## Open questions for user (decide before W1 starts)

1. **Brand color shift** — adopt cobalt indigo as `primary`? (Current is near-black/near-white monochrome.) Or keep monochrome + add indigo only as `accent`?
2. **Glassmorphism depth** — keep `card/95 backdrop-blur-md` everywhere, or reduce to hero/dashboard only?
3. **Wave order** — current order: foundation → shell/dashboard → data surfaces → ghost/landing → verify. Or start with **shell + dashboard** (highest visible impact) and put tokens in W0.5?
4. **Tab primitive** — keep custom `TabTransition + <Activity>` or migrate to Base UI `Tabs` (gains a11y for free but loses `direction` animation)?
5. **GSAP strictness** — block `power2/3.out` etc via ESLint custom rule, or rely on convention + code review?

Default if no response: cobalt indigo primary, full glassmorphism on hero/dashboard only, current wave order, keep custom TabTransition, ESLint custom rule in W1.
