<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# App (Next.js App Router)

## Purpose

Next.js App Router directory containing all pages, layouts, and one API route. Uses route groups to separate authenticated (`(app)`), auth (`(auth)`), and public ghost-member (`(public)`) flows. The root layout wraps the app with `AppProviders` (`ThemeProvider` + `LocaleProvider` + `AuthProvider`) and the Sonner toaster.

## Key Files

| File                      | Description                                                                                                                                                                              |
| ------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `layout.tsx`              | Root layout — `Outfit` font via `next/font/google`, Vietnamese lang, luminous shared background, `AppProviders` wrapper, Sonner `<Toaster>` with `richColors` and `position="top-right"` |
| `page.tsx`                | Home page — renders `LandingView` for guests, tenant picker/create/join for authenticated users, persists last selected tenant, supports copilot panel helpers                           |
| `globals.css`             | Global styles — TailwindCSS 4 imports, oklch light/dark tokens, luminous background variables, animation utilities                                                                       |
| `api/copilotkit/route.ts` | CopilotKit runtime route backed by `@ag-ui/agno` agent integration                                                                                                                       |

## Subdirectories

| Directory   | Purpose                                                                                                                                    |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `(app)/`    | Authenticated route group with sidebar layout, tenant-scoped pages, guide, join, global notifications, and profile (see `(app)/AGENTS.md`) |
| `(auth)/`   | Authentication route group with centered card layout for login/register (see `(auth)/AGENTS.md`)                                           |
| `(public)/` | Public route group for ghost member portal — share login (`/t/{id}/share`) and ghost dashboard (`/t/{id}/share/dashboard`)                 |

## For AI Agents

### Working In This Directory

- The root `layout.tsx` is a Server Component that imports `AppProviders` from `@/components/AppProviders`
- `AppProviders` is a Client Component that wraps `ThemeProvider`, `LocaleProvider`, and `AuthProvider`
- `page.tsx` is a Client Component because it uses `useAuth`, `useRouter`, `useState`, GSAP, and tenant APIs
- Route groups use parentheses to organize pages without affecting URL paths
- `globals.css` uses TailwindCSS 4 syntax and CSS custom properties for theming; avoid legacy `tailwind.config.js` patterns
- `(public)` is for unauthenticated ghost-member flows, distinct from `(auth)` login/register

### Testing Requirements

- Test root layout provider composition and toaster rendering
- Test `page.tsx` guest vs authenticated rendering paths
- Test last-tenant redirect behavior on the home page
- Test GSAP-related pages do not break in the test environment

### Common Patterns

- **Server vs Client components**: layouts may stay server-side; interactive pages/providers use `'use client'`
- **Auth-aware rendering**: `page.tsx` switches between marketing and tenant-management UI based on `useAuth()`
- **Provider composition**: root app state is centralized in `AppProviders`
- **Public ghost flow**: share pages live in `(public)` and use ghost-token aware APIs from `lib/api.ts`

## Dependencies

### Internal

- `../components/AppProviders.tsx` — root provider composition
- `../lib/context/auth.tsx` — `AuthProvider` and `useAuth()`
- `../lib/context/locale-context.tsx` — locale state and translator
- `../lib/context/theme-context.tsx` — light/dark/system theme state
- `../lib/api.ts` — tenant APIs and ghost-aware API client helpers
- `../lib/context/storage.ts` — last-tenant persistence helpers
- `../components/landing/LandingView.tsx` — guest landing experience

### External

- `next/font/google` — Outfit font loading
- `sonner` — global toast UI
- `gsap` — home-page and page-chrome animation support
- `@copilotkit/runtime` + `@ag-ui/agno` — CopilotKit API route integration

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
