# UI/UX Audit — CourtPay — 2026-09-29

Status: in progress. Final write at `audit.md` once all inventories land.

## Sections (target)

1. **Surface inventory** — routes, components, screens, entry points
2. **Design tokens** — colors, type, spacing, radius, shadow, motion
3. **Motion audit** — GSAP usage, easings, durations, accessibility
4. **Component health** — props, duplication, single-responsibility violations, tests
5. **Interaction patterns** — modals/sheets, forms, filters, navigation
6. **Accessibility** — contrast, focus rings, ARIA, keyboard, reduced-motion
7. **Responsive behavior** — breakpoints, mobile-first, touch targets
8. **Empty / loading / error states** — coverage, quality
9. **i18n coverage** — bilingual gaps
10. **Code health signals** — TDD coverage, lint, type, test mocks (GSAP)

## Findings (running)

### Components (from agent `a506248a2ad637b92`)
- ~125 components across 22 subdirs + 21 top-level `.tsx`
- 24 GSAP-using files (top-level + subdirs)
- 5 animation primitives in `motion/*` — all GSAP, all tested
- Test coverage gaps: `dashboard/`, `events/`, `finance/`, `cash-out/`, `init/`, `landing/`, `join/qr/`, `bank-configs/`, `settings/group|profile/`, `members/DebtListPanel.tsx`, `members/MemberDetailSidePanel.tsx` untested
- **Duplication candidates:**
  - QR components scattered: `transactions/`, `settings/group/`, `join/qr/`, `copilot/`
  - Panel primitives: `ui/side-panel` + `ui/sheet` + multiple custom `*SidePanel`/`*DetailPanel`
  - Modal/dialog: `ui/dialog` + custom `EventModal`/`*Dialog`
  - `members/GhostBadge` vs `ghost/QuickSignUpCard` overlap

### Routes (from agent `adc5cf6355b6eb34f`)
- 27 pages, 4 layouts, 1 API route
- 18 in `(app)` (7 top + 11 tenant), 3 in `(public)` (ghost portal), 4 in `(auth)`
- Only 3 page tests: dashboard, finance, member detail
- Zero `error.tsx` / `loading.tsx` / `not-found.tsx` boundaries anywhere
- `(app)/AGENTS.md` references 7 dead routes; missing 4 actual routes (calendar, activity, archive, server redirects)
- 4 redirect stubs without tests (join, join/qr, t/[id], t/[id]/events)
- `/t/[id]/events` → `/calendar` redirect implies `calendar` is the canonical events surface

### Design tokens (from agent `a378e808611b087d6`)
- OKLCH palette, light/dark pairs, neutral monochrome primary
- `--primary` is near-black in light, near-white in dark (no brand color)
- `--accent` emerald defined but inconsistently referenced; chart/sidebar tokens undefined
- Outfit font CSS var `--font-outfit` declared but unset — `next/font/google` not called
- `--font-heading` / `--font-serif` self-referential, resolve to nothing
- Radius scale derived from `--radius: 1rem`; many arbitrary overrides (`rounded-[2.5rem]`)
- Motion tokens defined twice (CSS vars + TS module), risk drift
- `prefers-reduced-motion` honored globally; GSAP `useGsapContext` helper present
- No custom shadow tokens; reliance on Tailwind defaults + arbitrary values
- Theme: tri-state (light/dark/system), localStorage key `courtpay.theme-mode`
