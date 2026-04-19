<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-13 -->

# App (Next.js App Router)

## Purpose

Next.js App Router directory containing all pages and layouts. Uses route groups to separate authenticated (`(app)`) and unauthenticated (`(auth)`) flows. The root layout wraps the entire app with the `AuthProvider` context and Sonner toaster.

## Key Files

| File          | Description                                                                                                                                                                    |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `layout.tsx`  | Root layout — PT Serif font, Vietnamese lang, `AuthProvider` wrapper, Sonner `<Toaster>` with `richColors` and `position="top-right"`                                          |
| `page.tsx`    | Landing/home page — shows marketing content for guests, tenant picker + create/join for authenticated users. Uses GSAP for entrance animations                                 |
| `globals.css` | Global styles — TailwindCSS 4 imports (`@import "tailwindcss"`, `tw-animate-css`, `shadcn/tailwind.css`), oklch color tokens for light/dark themes, `--font-serif` font-family |

## Subdirectories

| Directory | Purpose                                                                                           |
| --------- | ------------------------------------------------------------------------------------------------- |
| `(app)/`  | Authenticated route group with sidebar layout, tenant-scoped pages (see `(app)/AGENTS.md`)        |
| `(auth)/` | Unauthenticated route group with centered card layout for login/register (see `(auth)/AGENTS.md`) |

## For AI Agents

### Working In This Directory

- The root `layout.tsx` is a Server Component — it imports `AuthProvider` (client) and renders children within it
- `page.tsx` is a Client Component (`'use client'`) because it uses `useAuth`, `useRouter`, `useState`, and GSAP
- Route groups `(app)` and `(auth)` use parentheses to organize routes without affecting the URL path
- `globals.css` uses TailwindCSS 4 syntax (`@theme inline`, `@import`, oklch colors) — do not use v3 `tailwind.config.js` patterns
- Dark mode class `.dark` toggles the entire color palette via CSS custom properties
- When adding new routes, decide which route group they belong to: `(auth)` for public pages, `(app)` for authenticated pages

### Testing Requirements

- Test that root layout renders with AuthProvider context
- Test that `page.tsx` redirects unauthenticated state correctly
- Test GSAP animation hooks do not cause errors in test environment

### Common Patterns

- **Server vs Client components**: Layouts can be Server Components; pages that use hooks/GSAP must be Client Components with `'use client'`
- **Auth-aware rendering**: `page.tsx` checks `useAuth()` to render different UI for guests vs authenticated users
- **GSAP entrance pattern**: `useEffect` with `gsap.from(ref, { opacity: 0, y: 20, duration: 0.5 })` on mount

## Dependencies

### Internal

- `../lib/auth.tsx` — `AuthProvider` and `useAuth` hook (used in root layout and page)
- `../lib/api.ts` — `tenantApi` for tenant listing/creation (used in home page)
- `../lib/types.ts` — `TenantResponse` type (used in home page)
- `../components/ui/button.tsx`, `card.tsx`, `input.tsx`, `label.tsx` — shadcn primitives for landing page

### External

- `next/font/google` — PT Serif font loading
- `sonner` — Toast notification component
- `gsap` — Animation library

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
