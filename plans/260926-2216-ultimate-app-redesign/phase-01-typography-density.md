# Phase 1 — Typography + Density Tokens

**Goal**: Apply Linear-style density (13px base, tabular nums, 6px radius, drop shadows). Single highest-impact, lowest-risk change.

**Reference**: research-260926-2216 §Pattern 4 (Compact dense typography).

**Files touched**: ~5 (tailwind config, globals.css, design-tokens.ts, 1-2 component audits).

---

## Tasks

### T1.1 — Extend design tokens

Fill `frontend/lib/design-tokens.ts`:

```typescript
export const tokens = {
  font: {
    base: "13px",       // was 14 — denser
    sm: "12px",
    lg: "14px",
    xl: "16px",
    hero: "28px",
    display: "32px",
    tabular: true,
  },
  radius: {
    sm: "4px",
    md: "6px",          // was 0.75rem
    lg: "10px",         // was 1rem
    xl: "14px",
    full: "9999px",     // for pills only
  },
  shadow: {
    none: "none",
    sm: "0 1px 2px rgba(0,0,0,0.04)",
    DEFAULT: "0 1px 3px rgba(0,0,0,0.06)",
  },
  spacing: {
    section: "1.25rem",  // tighter than 1.5rem
    card: "0.875rem",    // card padding
  },
  color: {
    text: "rgb(10, 10, 10)",
    textMuted: "rgb(107, 114, 128)",
    border: "rgb(229, 231, 235)",
  },
} as const;
```

### T1.2 — Update tailwind theme

Edit `frontend/components.json` or create `frontend/tailwind.config.ts` (if not using CSS-only):

```typescript
// If using @tailwindcss/postcss with v4 theme: edit globals.css directly
// Add to frontend/app/globals.css:
@theme {
  --font-sans: "Outfit", system-ui, sans-serif;
  --text-base: 0.8125rem;       /* 13px */
  --text-sm: 0.75rem;
  --text-lg: 0.875rem;
  --text-xl: 1rem;
  --text-2xl: 1.5rem;           /* hero */
  --radius-sm: 0.25rem;
  --radius-md: 0.375rem;        /* 6px */
  --radius-lg: 0.625rem;
  --radius-xl: 0.875rem;
  --shadow-card: 0 1px 2px rgba(0,0,0,0.04);
}
```

### T1.3 — Add tabular-nums utility

Add to `frontend/app/globals.css`:

```css
.amount, .tabular {
  font-variant-numeric: tabular-nums;
}
```

Apply class to any element rendering currency. Audit: search for `formatVnd(` usages in `dashboard/page.tsx`, `finance/page.tsx`, `members/page.tsx` and add `className="amount"`.

### T1.4 — Drop heavy shadows

Find components using `shadow-xl`, `shadow-2xl`:

```bash
grep -rn "shadow-xl\|shadow-2xl" frontend/components/ frontend/app/
```

For each, replace with `border border-border` (use the new `--color-border` token).

**Keep** `shadow-sm` and `shadow` (subtle elevation). **Drop** `shadow-xl`, `shadow-2xl` from cards.

### T1.5 — Audit radius usage

```bash
grep -rn "rounded-2xl\|rounded-3xl" frontend/components/ frontend/app/
```

Replace with new radius scale:
- `rounded-2xl` (1rem) → `rounded-lg` (10px) for cards
- `rounded-3xl` (1.5rem) → `rounded-xl` (14px) for hero containers
- `rounded-full` stays for pills, avatars

### T1.6 — Update base font size

In `frontend/app/layout.tsx` or `globals.css`:

```css
body {
  font-size: 13px;  /* was 14px via Tailwind default */
  line-height: 1.5;
}
```

### T1.7 — Audit GSAP usages (keep GSAP, use surgically)

GSAP stays — it's the motion library for smooth UX. But current usage is wrong: many places re-trigger animations on every state change. Audit + classify:

```bash
grep -rln "gsap\." frontend/components/ frontend/app/ > /tmp/gsap-files.txt
```

For each file, classify each `gsap.fromTo` / `gsap.to` / `gsap.timeline` call:

| Pattern | Classification | Action |
|---|---|---|
| Entrance on first mount (`useEffect` + `gsap.fromTo`) | **Keep**, but gate with `useRef` | Add `hasAnimated.current` guard so it fires once |
| Collapse/expand (sidebar width, panel toggle) | **Migrate to CSS** | Replace with `transition-[width] duration-200 ease-out` |
| Sequential list reveal (`stagger`) | **Keep** | GSAP is right tool for sequenced motion |
| Modal/dialog entrance | **Keep** | Smooth entrance + exit matters |
| Hover/scale effects | **Migrate to CSS** | `hover:scale-105 transition-transform` |
| `gsap.context` + dynamic targets | **Keep** | GSAP context for cleanup is correct |

Apply classification per file. Do NOT remove `gsap` from `package.json`.

Add audit report to `phase-11-verification.md` evidence.

---

## Verification

- [ ] `bun run build` passes
- [ ] `bun test` passes
- [ ] Visual smoke: dashboard, finance, members screens render with denser layout
- [ ] `grep -rn "shadow-xl\|shadow-2xl\|rounded-3xl" frontend/app/ frontend/components/` returns ≤2 hits (only intentional)
- [ ] Currency amounts have `tabular-nums` rendering
- [ ] GSAP audit complete: every `gsap.fromTo` in `useEffect` has `hasAnimated` guard or is intentionally repeating
- [ ] Bundle size delta: `gsap` chunk size unchanged (dep kept)

## Done when

Density tokens live, base font is 13px, no more heavy shadows on cards, radii tightened, GSAP used surgically (first-mount entrance + sequenced reveals only, no re-animations on data refresh). App reads denser without restructuring any component logic.

Phase 2 (frontend dedupe) builds on this.
