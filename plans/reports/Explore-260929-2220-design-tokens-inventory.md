# Design Tokens Inventory (Frontend)

Scope: catalog all design tokens used across `/media/congtuong/D/personal/badminton_management/frontend`. Read-only scan.

## Relevant Files

- `/media/congtuong/D/personal/badminton_management/frontend/app/globals.css` — sole source of CSS custom properties (tokens) and `@theme inline` mappings.
- `/media/congtuong/D/personal/badminton_management/frontend/components.json` — shadcn/ui config (`style: base-nova`, baseColor `neutral`, cssVariables true, css path `app/globals.css`, no tailwind config file).
- `/media/congtuong/D/personal/badminton_management/frontend/lib/context/theme-context.tsx` — ThemeProvider (mode `light | dark | system`, stored in `localStorage` under `courtpay.theme-mode`, toggles `.dark` on `<html>`).
- `/media/congtuong/D/personal/badminton_management/frontend/lib/theme-mode.ts` — `resolveEffectiveTheme` helper (no React).
- `/media/congtuong/D/personal/badminton_management/frontend/lib/helpers/utils.ts` — `cn()` helper (`clsx` + `tailwind-merge`).
- `/media/congtuong/D/personal/badminton_management/frontend/lib/motion/tokens.ts` — `D` duration constants (seconds).
- `/media/congtuong/D/personal/badminton_management/frontend/lib/motion/easings.ts` — `E` cubic-bezier easing constants.
- `/media/congtuong/D/personal/badminton_management/frontend/lib/motion/gsap-context.ts` — `useGsapContext` hook.
- `/media/congtuong/D/personal/badminton_management/frontend/app/layout.tsx` — Root layout. References `var(--font-outfit)` in body via `globals.css`; does **not** import or call `next/font/google` (AGENTS.md claims it does).
- `/media/congtuong/D/personal/badminton_management/frontend/components/AppProviders.tsx` — Provider stack: `ThemeProvider > LocaleProvider > AuthProvider`.
- `/media/congtuong/D/personal/badminton_management/frontend/postcss.config.mjs` — Tailwind v4 PostCSS plugin (`@tailwindcss/postcss`).
- `/media/congtuong/D/personal/badminton_management/frontend/package.json` — `tailwindcss ^4`, `tw-animate-css ^1.4.0`, `gsap ^3.14.2`.

## Color Palette (from globals.css `:root` / `.dark`)

All tokens are OKLCH. Light/dark pairs:

| Token | Light (`:root`) | Dark (`.dark`) |
|---|---|---|
| `--background` | `oklch(1 0 0)` (white) | `oklch(0.145 0 0)` (near-black) |
| `--foreground` | `oklch(0.145 0 0)` | `oklch(0.985 0 0)` |
| `--card` | `oklch(1 0 0 / 0.7)` (translucent) | `oklch(0.205 0 0 / 0.88)` |
| `--card-foreground` | `oklch(0.145 0 0)` | `oklch(0.985 0 0)` |
| `--popover` | `oklch(1 0 0)` | `oklch(0.205 0 0)` |
| `--popover-foreground` | `oklch(0.145 0 0)` | `oklch(0.985 0 0)` |
| `--primary` | `oklch(0.145 0 0)` (near-black) | `oklch(0.985 0 0)` (near-white) |
| `--primary-foreground` | `oklch(0.985 0 0)` | `oklch(0.145 0 0)` |
| `--secondary` | `oklch(0.97 0 0)` | `oklch(0.26 0 0)` |
| `--secondary-foreground` | `oklch(0.205 0 0)` | `oklch(0.985 0 0)` |
| `--muted` | `oklch(0.97 0 0)` | `oklch(0.26 0 0)` |
| `--muted-foreground` | `oklch(0.556 0 0)` | `oklch(0.72 0 0)` |
| `--accent` | `oklch(0.65 0.2 160)` — **Emerald accent (commented)** | (not redefined in dark — inherits light) |
| `--accent-foreground` | `oklch(1 0 0)` | (not redefined) |
| `--destructive` | `oklch(0.577 0.245 27.325)` | (not redefined in dark) |
| `--border` | `oklch(0.922 0 0 / 0.5)` | `oklch(0.3 0 0 / 0.7)` |
| `--input` | `oklch(0.922 0 0)` | `oklch(0.3 0 0 / 0.9)` |
| `--ring` | `oklch(0.708 0 0)` | `oklch(0.7 0 0)` |

**Note:** In light mode `--primary` is near-black and `--primary-foreground` is near-white (neutral monochrome). In dark mode, the inverse. This is the `base-nova` style applied to a `neutral` base.

**Chart tokens** (`--chart-1` ... `--chart-5`) and **Sidebar tokens** (`--sidebar`, `--sidebar-primary`, `--sidebar-accent`, etc.) are referenced via `@theme inline` mapping but **never defined** in `:root` or `.dark`.

**Background system tokens** (Luminous):
- `--luminous-base`: radial-gradient (light: white→off-white, dark: slate-900→slate-950)
- `--orb-blue`, `--orb-emerald`, `--orb-purple`: aliased to `var(--color-blue-300|emerald-200|purple-300)` (light) / `-900` (dark)
- `--grid-color`: `rgba(0,0,0,0.1)` light / `rgba(255,255,255,0.05)` dark

## Typography

- Root font family: **`Outfit`** (declared via `font-family: var(--font-outfit), system-ui, sans-serif` in `body`). The CSS var `--font-outfit` is referenced but **not defined** in `globals.css` and `layout.tsx` does not call `next/font/google` — the var is unset (see Risks).
- `font-heading` / `font-serif` aliases: both `globals.css` declarations are self-referential (`--font-serif: var(--font-serif);` and `--font-heading: var(--font-serif);`) — they resolve to nothing.
- Layout body classes: `font-sans` (Tailwind v4 default sans-serif stack), `h-full`, `antialiased`, `bg-background text-foreground`.
- Heading utility used in pages: `font-heading font-bold|font-black tracking-tight` with sizes `text-xl`, `text-2xl`, `text-3xl`, `text-4xl`, `lg:text-5xl`, `lg:text-6xl`.
- UI text sizes observed in `lib/ui/*`: `text-xs`, `text-sm`, `text-[0.8rem]`.
- Weights observed: `font-normal`, `font-medium`, `font-semibold`, `font-bold`, `font-black`.
- Custom breakpoint: `--breakpoint-xs: 380px` (added via `@theme inline`).

## Spacing Scale

Tailwind v4 **default spacing scale** (no custom overrides detected). Padding/gap utilities used: `p-1`, `p-2`, `p-3`, `p-4`, `p-6`, `p-8`, `px-3`, `px-4`, `px-6`, `py-1.5`, `py-12`, `gap-1`, `gap-2`, `gap-3`, `gap-1.5`. Sizing: `h-6`/`h-7`/`h-8`/`h-9`/`h-10`/`h-11`/`h-12`/`h-14`/`h-16`, `w-10`/`w-11`/`w-12`/`w-14`/`w-16`, `size-6`/`size-7`/`size-8`/`size-9` (used in `button.tsx` variant sizes).

## Radius Scale

Defined via `@theme inline` from a single `--radius: 1rem` base:
- `--radius-sm` = `0.6rem` (9.6px)
- `--radius-md` = `0.8rem` (12.8px)
- `--radius-lg` = `1rem` (16px) ← default
- `--radius-xl` = `1.4rem` (22.4px)
- `--radius-2xl` = `1.8rem` (28.8px)
- `--radius-3xl` = `2.2rem` (35.2px)
- `--radius-4xl` = `2.6rem` (41.6px)

Observed in components: `rounded-sm`, `rounded-md`, `rounded-lg`, `rounded-xl`, `rounded-2xl`, `rounded-3xl`, plus many one-off arbitrary values `rounded-[2rem]`, `rounded-[2.5rem]`, `rounded-[3rem]`, `rounded-[min(var(--radius-md),10px)]` (button size variants), `rounded-full` (badges, FAB).

## Shadow Scale

**No custom shadow tokens defined.** Components rely on Tailwind v4 default utilities:
- `shadow-sm`, `shadow`, `shadow-md`, `shadow-lg`, `shadow-xl`, `shadow-2xl`, `shadow-inner`
- Colored shadows: `shadow-xl shadow-primary/10`, `shadow-2xl shadow-primary/20`
- One-off arbitrary shadows: e.g., `shadow-[0_20px_60px_-40px_rgba(14,165,233,0.6)]`, `shadow-[0_30px_90px_-50px_rgba(15,23,42,0.75)]`, `shadow-[-30px_0_80px_-65px_rgba(15,23,42,0.75)]`.

## Motion (durations / easings)

Defined twice — CSS custom properties in `globals.css` AND a TS module under `lib/motion/`.

CSS (`globals.css :root`):
- `--d-fast: 100ms`
- `--d-base: 300ms`
- `--d-layout: 400ms`
- `--d-entrance: 600ms`
- `--ease-quart: cubic-bezier(0.25, 1, 0.5, 1)` (default UI)
- `--ease-quint: cubic-bezier(0.22, 1, 0.36, 1)`
- `--ease-expo: cubic-bezier(0.16, 1, 0.3, 1)` (entrances)
- Plus a global `transition: ... 0.3s ease` rule on `*` for `background-color`, `border-color`, `color`, `fill`, `stroke`.
- `@keyframes page-fade-in` (`opacity 0→1`, `translateY(6px → 0)`, 0.25s `ease-out`) and utility class `animate-page-in`.

TS (`lib/motion/tokens.ts`, `easings.ts`):
- `D = { instant: 0, fast: 0.1, base: 0.3, layout: 0.4, entrance: 0.6 }` (seconds)
- `E = { quart, quint, expo }` (cubic-bezier strings)
- `EXIT_RATIO = 0.75`; `STAGGER = 0.04`; `STAGGER_MAX_TOTAL = 0.5`
- `useGsapContext(setup, deps)` helper wraps `gsap.context()` with `ctx.revert()` cleanup.

Sample durations seen in components: `duration-200`, `duration-300`, `duration-500` (Tailwind transition classes), and `gsap.to(...0.1 / 0.4)` in theme toggle. `prefers-reduced-motion` is honored globally (animation/transition clamped to 0.01ms).

## Theme System

- **Mode**: tri-state — `light | dark | system` (`ThemeMode` in `lib/theme-mode.ts`).
- **Storage**: `localStorage['courtpay.theme-mode']`.
- **Application**: `ThemeProvider` adds/removes `.dark` on `document.documentElement` based on `resolveEffectiveTheme(mode, prefersDark)`. Listens to `matchMedia('(prefers-color-scheme: dark)')` changes.
- **Toggle animation**: GSAP fade-flash (`opacity: 0.8 → 1`, 0.1s + 0.4s `power2.out`) on theme change.
- **Provider order**: `ThemeProvider > LocaleProvider > AuthProvider` (from `AppProviders.tsx`).

## Tailwind Version

**v4** (confirmed by `tailwindcss ^4` + `@tailwindcss/postcss ^4` in `package.json`, `postcss.config.mjs` using `@tailwindcss/postcss`, and the v4-style `@import "tailwindcss"` + `@theme inline` + `@custom-variant` syntax in CSS). No `tailwind.config.{js,ts}` exists; configuration is CSS-first via `@theme inline` in `globals.css`. `components.json` confirms `"config": ""`.

## Patterns

- Single source of truth for design tokens is `globals.css`. Everything else (TS motion modules, `cn()` helper) is a JS-side companion.
- Tailwind v4's `@theme inline` indirection (e.g. `--color-background: var(--background)`) lets utility classes like `bg-background`, `text-foreground`, `border-border` resolve to the same OKLCH vars.
- Component code widely references Tailwind palette colors by name (`bg-slate-800`, `bg-emerald-500`, `text-sky-500`, `border-slate-200`) instead of semantic tokens, often with dark-mode overrides (`dark:bg-slate-900`).
- Motion discipline is codified via the `D` / `E` objects and the `motion-craft` comments; component code prefers GSAP over CSS transitions for non-trivial motion.
- The shadcn `base-nova` style with `neutral` base color yields a near-monochrome palette with emerald `--accent` and red `--destructive`.

## Risks

1. **Unresolved font variables**: `--font-outfit`, `--font-serif`, `--font-heading` are referenced but never defined. `app/layout.tsx` does not call `next/font/google`. AGENTS.md claim "Outfit font via `next/font/google`" is **out of sync** with the code. Without the var being set, `body { font-family: var(--font-outfit), system-ui, sans-serif; }` falls through to `system-ui, sans-serif`. The self-referencing `--font-serif: var(--font-serif)` and `--font-heading: var(--font-serif)` are similarly broken.
2. **Unresolved chart/sidebar tokens**: `--chart-1..5` and all `--sidebar-*` vars are mapped via `@theme inline` but never assigned in `:root` or `.dark`. Utility classes like `bg-chart-3` would resolve to nothing.
3. **`--accent` not redefined for dark mode**: The emerald accent keeps the same value in `.dark`, while every other color flips. If this is intentional, fine; if not, dark surfaces will retain the same hue contrast.
4. **`components.json` baseColor mismatch**: Declared `baseColor: "neutral"` but the `:root` and `.dark` blocks are hand-rolled OKLCH values, not the stock shadcn neutral palette. Future `shadcn add` operations may overwrite or conflict with these custom values.
5. **Heavy use of arbitrary Tailwind values** (`rounded-[2rem]`, `rounded-[2.5rem]`, `rounded-[3rem]`, custom shadow strings) bypasses the radius/shadow scales and makes global design adjustments inconsistent.
6. **Global `transition` rule on `*`** in `globals.css` adds 0.3s ease to every property change, which can conflict with explicit `transition-all duration-300` declarations (last-wins). Combined with `prefers-reduced-motion`, this should be verified under real interaction.

## Unresolved Questions

- None. All sources in scope were located and read; remaining files (`app/AGENTS.md`, `components/AGENTS.md`, `lib/AGENTS.md`) confirm the same posture but contain no token definitions.
