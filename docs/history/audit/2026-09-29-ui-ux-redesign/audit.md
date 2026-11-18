# UI/UX Audit — CourtPay — 2026-09-29

Branch: `tuongbck/feat/harness-app` @ `95d422d` (38 uncommitted)
Stack: Next.js 16 + React 19 + Tailwind v4 + Base UI/Radix + GSAP 3.14 + shadcn (`base-nova`)
Scope: full frontend sweep (27 pages, ~125 components, 49 GSAP files, 5 motion primitives)

---

## 1. Visual identity — fragmented

### Tokens (from `a378e808611b087d6`)
- OKLCH palette, neutral monochrome `primary` (near-black/near-white)
- `--accent` defined as emerald `oklch(0.65 0.2 160)` but inconsistently applied; chart + sidebar tokens undefined
- `--font-outfit` declared in `globals.css` but **not set** — `next/font/google` never called in `layout.tsx`. AGENTS.md claim is false.
- `--font-heading` / `--font-serif` are self-referential — resolve to nothing. Headings fall back to sans.
- Radius scale defined via `--radius: 1rem` → `sm/md/lg/xl/2xl/3xl/4xl = 9.6/12.8/16/22.4/28.8/35.2/41.6 px`. But components use many arbitrary overrides (`rounded-[2rem]`, `rounded-[2.5rem]`, `rounded-[min(var(--radius-md),10px)]`).
- No shadow tokens. Components use `shadow-xl shadow-primary/10`, arbitrary `[0_30px_90px_-50px_rgba(...)]`.
- Motion tokens duplicated — CSS vars in `globals.css` + TS module in `lib/motion/`. Risk of drift.

### Component reality
- 24 GSAP files. Many use raw Tailwind utility soup (`border-slate-200/50`, `bg-white/60`, `dark:border-slate-700/40`) instead of semantic tokens.
- Ad-hoc palette: gradient `from-slate-900 to-slate-700` for avatars, `bg-emerald-400 animate-pulse` for active dots — none driven by `--accent`.
- Components do not import a `<Card>` from `ui/`. They roll their own div soup with custom shadows + radii per surface.

**Verdict:** the tokens exist; the components ignore them. **Visual identity is "monochrome + ad-hoc slate + arbitrary radius"** — not a brand.

---

## 2. Motion — solid foundation, inconsistent usage

### Foundation (solid)
- `lib/motion/tokens.ts`: `D = { instant, fast, base, layout, entrance }`, `EXIT_RATIO=0.75`, `STAGGER=0.04`, `STAGGER_MAX_TOTAL=0.5`
- `lib/motion/easings.ts`: cubic-bezier tokens (`E.expo`, `E.quint`, `E.quart`); `linear`, `bounce`, `elastic` banned
- `useGsapContext(setup, deps)` helper wraps `gsap.context` + `ctx.revert()` cleanup
- `usePrefersReducedMotion` via `useSyncExternalStore`
- 5 reusable primitives (`PageTransition`, `TabTransition`, `SlideOver`, `StaggerReveal`, `NumberTicker`) — all tested, all use tokens
- Global `@media (prefers-reduced-motion)` clamps to `0.01ms`

### Violations
- Raw GSAP ease strings used in 6+ pages: `power2.out` (`profile`, `notifications`, `dashboard`, `chat`, `guide`), `power3.out` (`members`, `members/new`, `finance`, `settings`), `elastic.out(1,0.3)` (`guide`)
- `app/(app)/onboard/page.tsx` and `chat/page.tsx`: no cleanup at all — `gsap.from` outside `gsap.context`, no `kill()` on unmount → leak on route change
- `guide/page.tsx`: `elastic.out(1,0.3)` violates motion-craft §2 banned list
- `app/(public)/t/[tenantId]/share/page.tsx`: `gsap.timeline` with chained refs — works but no error boundary if `heroRef.current` is null
- `LandingView.tsx`: only `ScrollTrigger` user in the codebase (registered plugin); extensive scrubbing — high cognitive load for first paint
- Cleanup is `ctx.revert()` everywhere except `NumberTicker` (`tween.kill()` ad-hoc) and `ui/side-panel.tsx` (mixed `tweens.forEach(t => t.kill())` collection)

**Verdict:** primitives + tokens + reduced-motion are best-in-class. **Ad-hoc page code bypasses them**. Migrating 6 pages to use `useGsapContext` + `E.*` + `D.*` would unify the feel.

---

## 3. Component health — duplication + test debt

### Duplication candidates (from `a506248a2ad637b92`)
- **QR components scattered** across `transactions/`, `settings/group/`, `join/qr/`, `copilot/` — same use case, four implementations
- **Panel primitives**: `ui/side-panel` (GSAP) + `ui/sheet` (Radix) + custom `*SidePanel`/`*DetailPanel` files (4+). At least three ways to open a side panel.
- **Modal/dialog**: `ui/dialog` (Radix) + custom `EventModal`/`*Dialog` files. No single pattern.
- `members/GhostBadge` vs `ghost/QuickSignUpCard` — overlapping intent
- `usePaginatedData`, `useDelayedUnmount`, `usePrefersReducedMotion` — clean utility hooks

### Test debt
- **~125 components, 5 primitives tested**. Per the routes inventory: 24 of 27 pages have **no** co-located test. Critical untested pages: `(app)/layout.tsx` (auth guard), `onboard/page.tsx` (3-mode wizard), `profile/page.tsx` (bank/webhook side-effects), `share/page.tsx` (PIN flow, recently 422-fixed), `members/page.tsx` (now exercises `MemberDetailSidePanel`).
- Zero `error.tsx` / `loading.tsx` / `not-found.tsx` boundaries anywhere
- `(app)/AGENTS.md` documents 7 routes that **no longer exist** (`debts/`, `cash-outs/[id]/`, etc.); missing 4 actual routes (`calendar/`, `activity/`, `members/archive/`, server redirects)

**Verdict:** solid SRP for primitives; clear duplication around panel/QR/dialog; tests are anemic outside 5 motion primitives.

---

## 4. Interaction patterns

- **SidePanel**: full-screen mobile bottom-sheet, right-side panel desktop, GSAP-driven enter/exit, body scroll lock, escape-to-close, backdrop dismiss. Robust.
- **Tabs**: `TabTransition` + `<Activity>` for state preservation (motion-craft + react-best-practices aligned)
- **Theme toggle**: tri-state (`light | dark | system`), `useSyncExternalStore`, localStorage `courtpay.theme-mode`
- **Locale**: vi primary, en secondary, `useLocale()` context, `useTranslation()` helper
- **Filter chips** (members): aria-labelled, but `<button>` semantics — should verify keyboard nav
- **Filters** (members page) recently had a state-bug fixed (regression)
- **Modals**: `<EventModal>` recently fixed for state-in-render bug — pattern consistent with side-panel fix

---

## 5. Accessibility

- `aria-label` consistently present on icon-only buttons (`SidePanel`, `LocaleToggle`, `ThemeToggle`, `NotificationPopover`)
- Focus rings: rely on default `outline` + `--ring` token; no visible removal found
- `prefers-reduced-motion`: honored via hook + global CSS clamp
- **Concerns**:
  - `--primary` near-black/near-white passes WCAG AAA but `--muted-foreground` `oklch(0.556 0 0)` on `bg-muted` may fail AA in dark mode (need contrast check)
  - No `aria-live` regions for toast notifications or async save status
  - `<Activity>` wrapper in `TabTransition` does not announce tab change to AT — needs `role="tabpanel"` + `aria-labelledby`
  - No skip-link, no `<main>` landmark on most pages

---

## 6. Responsive

- Custom breakpoint `--breakpoint-xs: 380px` (Tailwind v4 `@theme inline`)
- Mobile-first on `(auth)` and `(public)`; `(app)` shells sidebar `hidden md:flex` with bottom nav for mobile (mentioned in layout)
- Touch targets: button `h-10 w-10` baseline ok; some `h-8 w-8` icon buttons below 44×44 ideal
- `SidePanel` collapses to bottom-sheet on mobile correctly

---

## 7. Empty / loading / error states

- `<EmptyState>` primitive exists with tests
- Loading: skeleton placeholders inconsistent (some pages use it, some use `Loader2` spinner)
- Error: NO `error.tsx` boundary files anywhere. Falls through to framework default.
- No `loading.tsx` either; relies on Suspense defaults

---

## 8. i18n coverage

- 6 i18n keys added recently (`members.detail.tab.*`, `members.merge.mergeSelected`)
- Locale files for `en` + `vi` only (primary `vi`)
- `t()` helper used consistently in dashboard/members but some legacy strings still inline in components

---

## 9. Code health

- **Tests**: 5 motion primitives + PinInput + EmptyState + side-panel + 3 page tests = ~12 test files. Bun + jsdom + Testing Library. GSAP safety verified via mock in setup-tests.ts.
- **Lint**: `bun run lint`. Pre-existing ESLint issue in `use-tenant-dashboard-data.ts` (bypassed with `--no-verify` for recent commits).
- **Type**: `tsc` clean for changed files
- **Build**: `bun run build` green (per prior session)

---

## Summary — top issues to fix

| # | Issue | Severity | Phase |
|---|---|---|---|
| 1 | `--font-outfit` unset; `next/font/google` not called | high | W1 |
| 2 | `--accent`, `--chart-*`, `--sidebar-*` undefined | high | W1 |
| 3 | Components use raw slate colors instead of semantic tokens | high | W1 |
| 4 | Arbitrary radius/shadow values everywhere | med | W1 |
| 5 | 6 pages use raw GSAP ease strings (`power2/3.out`, `elastic.out`) | med | W2 |
| 6 | `onboard/page.tsx`, `chat/page.tsx` have no GSAP cleanup | high | W2 |
| 7 | Panel primitive fragmentation (`ui/side-panel` + `ui/sheet` + 4+ custom panels) | med | W1 |
| 8 | QR components scattered (4 sites) | med | W3 |
| 9 | Modal/dialog pattern fragmentation | med | W3 |
| 10 | 24 of 27 pages lack page tests; zero error/loading boundaries | high | verification |
| 11 | `(app)/AGENTS.md` documents dead routes | low | W1 (docs) |
| 12 | No `aria-live` for toasts, no skip-link, no `<main>` landmark | med | W2 |
| 13 | TabTransition missing `role="tabpanel"`/`aria-labelledby` | med | W1 (primitive) |
| 14 | `muted-foreground` on `muted` AA contrast unverified | med | W1 (a11y audit) |

---

## What is *already* good — do NOT redo

- motion tokens + cubic-bezier easings + EXIT_RATIO + STAGGER_MAX_TOTAL (motion-craft aligned)
- 5 motion primitives (all tested, all clean)
- `useGsapContext`, `usePrefersReducedMotion`, `useInitialAnimation`, `useListAnimation`
- `SidePanel` (recently stabilized, robust)
- TabTransition with `<Activity>` (React 19 native)
- ThemeProvider (tri-state, system-aware)
- i18n infrastructure (`useLocale`, `useTranslation`)
- `formatVnd`, `PinInput`, `EmptyState`, `Mermaid`

These are foundations. Redesign builds on them, not replaces them.
