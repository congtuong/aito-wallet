<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Frontend

## Purpose
Next.js 16 (React 19) single-page application for the Badminton Fee Management system (CourtPay). Provides a multi-tenant UI with authentication, tenant/group management, expense splitting, payment tracking, transfers, recurring expenses, reports, and activity history. Connects to a FastAPI backend at `localhost:8000` via a typed API client with JWT authentication.

## Key Files
| File | Description |
|------|-------------|
| `package.json` | Dependencies: Next.js 16.2.3, React 19.2.4, GSAP 3.14, Recharts 3.8, shadcn 4.2, Sonner 2.0, lucide-react |
| `next.config.ts` | Next.js configuration (currently default, no custom rewrites/proxies) |
| `tsconfig.json` | TypeScript strict mode, bundler module resolution, `@/*` path alias to project root |
| `components.json` | shadcn/ui config: `base-nova` style, RSC enabled, `@/components/ui` alias, lucide icons |
| `eslint.config.mjs` | ESLint flat config with `eslint-config-next` |
| `postcss.config.mjs` | PostCSS with `@tailwindcss/postcss` plugin (TailwindCSS 4) |
| `Dockerfile` | Bun Alpine image, `bun install --frozen-lockfile` + `bun run build`, exposes port 3000 |
| `.env.local.example` | Template for `NEXT_PUBLIC_API_URL` (defaults to `http://localhost:8000`) |
| `CLAUDE.md` | References `@AGENTS.md` for AI agent instructions |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `app/` | Next.js App Router pages, layouts, route groups `(app)` and `(auth)` (see `app/AGENTS.md`) |
| `components/` | React components: domain components + shadcn/ui primitives in `ui/` (see `components/AGENTS.md`) |
| `lib/` | Shared utilities: API client, auth context, TypeScript types, helpers (see `lib/AGENTS.md`) |
| `public/` | Static assets (not documented) |

## For AI Agents

### Working In This Directory
- **Next.js 16 breaking changes**: Read `node_modules/next/dist/docs/` before writing Next.js-specific code — APIs may differ from training data
- Run `bun run dev` for development server (port 3000), `bun run build` for production build, `bun run lint` for ESLint
- All monetary values are VND integers — use `formatVnd()` from `lib/api.ts` for display
- Path alias `@/*` maps to the `frontend/` directory root (configured in `tsconfig.json` and `components.json`)
- Backend API base URL is set via `NEXT_PUBLIC_API_URL` env var (defaults to `http://localhost:8000`)
- The app uses Vietnamese (vi) as the primary language (`<html lang="vi">`)
- Font: PT Serif loaded via `next/font/google` as `--font-serif` CSS variable
- TailwindCSS 4 with oklch-based color tokens in `app/globals.css` — extend colors via CSS custom properties, not `tailwind.config`
- shadcn/ui style is `base-nova` — use `npx shadcn@latest add <component>` to add new primitives
- UI language is Vietnamese; keep user-facing strings in Vietnamese unless they are technical labels

### Testing Requirements
- Run tests: `bun test` or `bun run test`
- Target: 80%+ coverage
- Use Playwright for E2E tests of critical user flows
- Use React Testing Library for component tests
- Test split calculations (equal/custom/percentage) thoroughly in `SplitForm`

### Common Patterns
- **Client components**: All interactive pages use `'use client'` directive — the app is primarily client-rendered
- **Auth guard**: `useAuth()` hook from `lib/auth.tsx` provides `{ user, token, isLoading, login, register, logout }`; authenticated layouts redirect to `/login` when `user` is null
- **API calls**: Domain-specific API objects from `lib/api.ts` (e.g., `cashOutApi.create()`, `tenantApi.list()`); all return typed Promises and throw `ApiError` on failure
- **Toast notifications**: Use `toast` from `sonner` for success/error feedback (configured in root layout with `richColors`)
- **GSAP animations**: Used for page entrance animations (`gsap.from` with opacity/y transitions); see `page.tsx` and `DebtGraph.tsx` for patterns
- **Route groups**: `(auth)` for login/register pages, `(app)` for authenticated pages with sidebar layout
- **Component props**: Use named `interface` for props, not `React.FC`

## Dependencies

### Internal
- `../backend/` — FastAPI backend providing REST API endpoints consumed by `lib/api.ts`
- `../PLAN.md` — Authoritative project plan with API endpoint specs and database schema

### External
| Package | Version | Purpose |
|---------|---------|---------|
| `next` | 16.2.3 | App Router, SSR/CSR, routing |
| `react` / `react-dom` | 19.2.4 | UI framework |
| `tailwindcss` | ^4 | Utility-first CSS (v4 syntax with `@theme`) |
| `shadcn` | ^4.2.0 | Component library CLI (base-nova style) |
| `gsap` | ^3.14.2 | Page/component entrance animations |
| `recharts` | ^3.8.1 | Charts for reports/debt visualization |
| `sonner` | ^2.0.7 | Toast notifications |
| `lucide-react` | ^1.8.0 | Icon library |
| `class-variance-authority` | ^0.7.1 | Component variant styling (used by shadcn) |
| `clsx` + `tailwind-merge` | ^2.1.1 / ^3.5.0 | `cn()` utility for className merging |
| `tw-animate-css` | ^1.4.0 | Animation utilities for TailwindCSS |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
