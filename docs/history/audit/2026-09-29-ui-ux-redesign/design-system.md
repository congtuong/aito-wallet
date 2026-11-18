# Design System — CourtPay — 2026-09-29 (DRAFT v1)

Branch: `tuongbck/feat/harness-app`. Builds on existing OKLCH token foundation + motion-craft alignment.

## Brand direction

**CourtPay = badminton group finance.** Vietnamese primary, EN secondary. Existing identity is monochrome + emerald accent. Proposal: deepen the identity with a single saturated brand color, warmer neutrals, and a stricter radius/shadow/type scale.

### Saturated brand color
- Primary brand: **cobalt indigo** — `oklch(0.55 0.18 265)` — financial trust + sport energy
- Accent (positive/CTA): **emerald** `oklch(0.65 0.2 160)` (preserved from current `--accent`)
- Destructive: `oklch(0.577 0.245 27.325)` (preserved)

This breaks from the current near-black/near-white `primary`. **Trade-off:** `--primary-foreground` text on `--primary` must remain AA — light mode uses near-white, dark mode uses near-black.

---

## 1. Color tokens (Tailwind v4 `@theme inline` from `:root`/`.dark`)

```css
:root {
  /* surfaces */
  --background: oklch(0.985 0.005 250);          /* warm off-white */
  --foreground: oklch(0.18 0.02 260);            /* warm near-black */
  --card: oklch(1 0 0 / 0.78);                    /* glassy */
  --card-foreground: oklch(0.18 0.02 260);
  --popover: oklch(1 0 0 / 0.92);
  --popover-foreground: oklch(0.18 0.02 260);

  /* brand */
  --primary: oklch(0.55 0.18 265);                /* cobalt indigo */
  --primary-foreground: oklch(0.99 0 0);

  /* supporting */
  --secondary: oklch(0.96 0.01 260);
  --secondary-foreground: oklch(0.22 0.02 260);
  --muted: oklch(0.95 0.008 260);
  --muted-foreground: oklch(0.5 0.02 260);        /* AA on muted */
  --accent: oklch(0.65 0.2 160);                  /* emerald */
  --accent-foreground: oklch(0.15 0.02 160);
  --destructive: oklch(0.577 0.245 27.325);
  --destructive-foreground: oklch(0.99 0 0);

  /* lines */
  --border: oklch(0.9 0.01 260 / 0.6);
  --input: oklch(0.92 0.008 260 / 0.9);
  --ring: oklch(0.55 0.18 265 / 0.6);             /* primary at 60% */

  /* chart series (NEW) */
  --chart-1: oklch(0.55 0.18 265);
  --chart-2: oklch(0.65 0.2 160);
  --chart-3: oklch(0.7 0.15 70);
  --chart-4: oklch(0.55 0.2 320);
  --chart-5: oklch(0.6 0.18 30);

  /* sidebar (NEW — bind to primary/accent) */
  --sidebar: oklch(0.99 0.005 260 / 0.85);
  --sidebar-foreground: oklch(0.18 0.02 260);
  --sidebar-primary: var(--primary);
  --sidebar-primary-foreground: var(--primary-foreground);
  --sidebar-accent: var(--accent);
  --sidebar-accent-foreground: var(--accent-foreground);
  --sidebar-border: var(--border);

  /* radius */
  --radius: 0.875rem;                             /* 14px base */
  --radius-sm: calc(var(--radius) - 4px);
  --radius-md: calc(var(--radius) - 2px);
  --radius-lg: var(--radius);
  --radius-xl: calc(var(--radius) + 4px);
  --radius-2xl: calc(var(--radius) + 8px);
  --radius-3xl: calc(var(--radius) + 16px);
  --radius-4xl: calc(var(--radius) + 24px);

  /* shadow tokens (NEW) */
  --shadow-color: oklch(0.18 0.02 260 / 0.08);
  --shadow-sm: 0 1px 2px var(--shadow-color);
  --shadow-md: 0 4px 12px var(--shadow-color);
  --shadow-lg: 0 12px 32px oklch(0.18 0.02 260 / 0.12);
  --shadow-xl: 0 24px 64px oklch(0.18 0.02 260 / 0.18);
  --shadow-glow-primary: 0 0 0 1px oklch(0.55 0.18 265 / 0.18), 0 8px 32px oklch(0.55 0.18 265 / 0.2);
  --shadow-glow-accent: 0 0 0 1px oklch(0.65 0.2 160 / 0.18), 0 8px 32px oklch(0.65 0.2 160 / 0.2);
}

.dark {
  --background: oklch(0.16 0.02 260);
  --foreground: oklch(0.97 0.005 250);
  --card: oklch(0.21 0.02 260 / 0.88);
  --card-foreground: oklch(0.97 0.005 250);
  --popover: oklch(0.22 0.02 260 / 0.95);
  --popover-foreground: oklch(0.97 0.005 250);

  --primary: oklch(0.7 0.16 265);                  /* lifted in dark */
  --primary-foreground: oklch(0.16 0.02 260);

  --secondary: oklch(0.26 0.02 260);
  --secondary-foreground: oklch(0.97 0.005 250);
  --muted: oklch(0.25 0.02 260);
  --muted-foreground: oklch(0.72 0.02 260);       /* AA on muted */
  --accent: oklch(0.7 0.2 160);
  --accent-foreground: oklch(0.16 0.02 160);

  --border: oklch(0.32 0.02 260 / 0.7);
  --input: oklch(0.3 0.02 260 / 0.9);
  --ring: oklch(0.7 0.16 265 / 0.7);
}
```

**Adoption rules:**
- Banned: raw `bg-slate-*`, `text-white`, `bg-emerald-*` outside `accent`/chart contexts
- Banned: arbitrary `rounded-[*]` — only `rounded-{sm,md,lg,xl,2xl,3xl,4xl}` from scale
- Banned: arbitrary `shadow-[*]` — use `--shadow-*` tokens

---

## 2. Typography

### Font loading — FIX W1
`layout.tsx` must call `next/font/google` for Outfit and a display variant. Variables exposed as `--font-outfit` and `--font-display`.

```ts
import { Outfit } from "next/font/google";
const outfit = Outfit({ subsets: ["latin", "vietnamese"], variable: "--font-outfit", display: "swap" });
// layout.tsx: <html className={outfit.variable}>
```

`body` then resolves `var(--font-outfit)` correctly.

### Scale (CSS vars exposed via `@theme inline`)
```
--text-xs: 0.75rem   --text-sm: 0.875rem   --text-base: 1rem
--text-lg: 1.125rem  --text-xl: 1.25rem    --text-2xl: 1.5rem
--text-3xl: 1.875rem --text-4xl: 2.25rem   --text-5xl: 3rem
--text-6xl: 3.75rem  --text-display: 4.5rem
```

- `body` line-height: `1.5`
- Heading line-height: `1.15`
- Tracking: `-0.02em` on `text-3xl+`, default elsewhere
- Weights used: `400`, `500`, `600`, `700` (drop `font-black` for body, keep for brand mark)

### Heading utility
- `--font-heading: var(--font-outfit)` (no separate serif; one family, varied weight)
- Drop the broken self-referential `--font-serif` and `--font-heading` declarations.

---

## 3. Motion (preserved + tightened)

**Existing motion-craft tokens stay.** Add a couple of guards:

```ts
// lib/motion/tokens.ts (additions)
export const PRESS = { duration: 0.1, scale: 0.97 };  // press feedback
export const MAGNETIC = { duration: 0.4, ease: "power2.out", maxDistance: 12 };
export const GLOW_PULSE = { duration: 2, repeat: -1, yoyo: true, ease: "sine.inOut" };
```

**Easing rule (codify):** any new GSAP call must use `E.expo | E.quint | E.quart` or `cubic-bezier()` literal from `E.*`. Lint via ESLint custom rule or pre-commit grep for raw `power\d|elastic|bounce` outside `lib/motion/`.

**Duration rule:** `< 100ms` only for `D.fast` (button press). Anything over `D.layout` (400ms) must justify in code comment.

---

## 4. Layout & spacing

- `--breakpoint-xs: 380px` (kept); add `--breakpoint-3xl: 1920px`
- Page gutter: `px-4 md:px-6 lg:px-8` standard
- Card padding: `p-4` mobile, `p-6` desktop
- Section gap: `space-y-6 md:space-y-8`
- Max content width: `max-w-screen-2xl mx-auto` for dashboards, `max-w-md` for forms

---

## 5. Component contract changes

### `<Card>` — semantic, not decorative
Add `variant` prop:
- `default` — `bg-card border border-border rounded-2xl`
- `glass` — `bg-card/60 backdrop-blur-md border border-border/40`
- `elevated` — `bg-card shadow-lg rounded-2xl`
- `glow-primary` / `glow-accent` — uses `--shadow-glow-*` tokens

### `<Button>` — semantic variants
Existing: `default`, `secondary`, `destructive`, `outline`, `ghost`, `link`. Add:
- `primary-glow` — uses `--shadow-glow-primary`
- `accent` — emerald CTA
- `soft` — tinted background of primary/accent at 10%

### `<SidePanel>` (already GSAP-driven)
- Drop legacy `ui/sheet` if `SidePanel` covers all needs
- All `*SidePanel`/`*DetailPanel` files use `<SidePanel>` only

### `<Dialog>` vs `<EventModal>` vs `*Dialog`
- Consolidate: `EventModal` becomes a `<Dialog>` with motion hooks; drop `*Dialog` wrappers

### Tab primitives
- `TabTransition` adds `role="tabpanel"`, `aria-labelledby={tabId}`, `id={panelId}`. Caller passes tabId/panelId from a `<Tabs>` wrapper (Base UI Tabs).

---

## 6. Accessibility contract

- All interactive elements: `aria-label` or visible text. Icon-only buttons never bare.
- Focus rings: `outline-2 outline-offset-2 outline-ring` baseline; no `outline-none` without replacement.
- Toasts: `<Toaster>` from sonner wraps each toast in `aria-live="polite"`.
- Skip-link: `<a href="#main" class="sr-only focus:not-sr-only">Skip to main</a>` in `app/layout.tsx`.
- `<main id="main">` landmark in `(app)/layout.tsx` and `(public)/layout.tsx`.
- Color contrast: every `muted-foreground` on `muted` passes 4.5:1 (verified W1 with chromatic script).

---

## 7. TDD contract

For every component change:
1. **Contract test first** — `*.test.tsx` colocated
2. **A11y test** — `axe` smoke via `@axe-core/react` in test setup or `jest-axe`
3. **Snapshot** for visual primitives (Button, Card, Input, Select, Table) — guard regressions
4. **Motion test** — `mockGsap()` from `setup-tests.ts` asserts target selector, duration token, easing token (not exact frame)
5. Run `bun run lint && bun test --watch=false` before commit

For motion primitives: tests assert **token usage** — `expect(gsap.to).toHaveBeenCalledWith(expect.objectContaining({ duration: D.base, ease: E.expo }))`.

For routes with side-effects: contract test + happy-path integration test (mock `fetch` via `lib/api.ts` mocks).

---

## 8. Visual identity bar — examples

```
Dashboard hero strip:
  bg: card/glass, border, rounded-2xl
  primary KPI number: NumberTicker, text-4xl font-bold text-primary
  secondary text: text-sm text-muted-foreground
  action button: Button variant="primary-glow"

Active nav item:
  bg: bg-primary text-primary-foreground shadow-glow-primary
  icon: scale-110 on hover, E.quart 0.2s

Member row hover:
  bg: hover:bg-accent/5, translate-x-1 on hover, E.quart 0.2s

Modal enter:
  SidePanel/Dialog enter: x: 24 → 0, opacity: 0 → 1, E.expo, D.layout
  exit: reverse at 75%

Empty state:
  illustration (lucide icon at 4xl size, text-muted-foreground)
  heading: text-lg font-semibold
  cta: Button variant="accent"
```
