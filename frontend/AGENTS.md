<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Frontend

## Purpose
Next.js 16 + React 19 frontend for CourtPay. It provides the authenticated tenant app, public landing experience, ghost-member portal, CopilotKit-powered assistant surfaces, recurring expense management, bank/QR payment flows, notifications, and settings integrations for AI providers and Telegram.

## Key Files
| File | Description |
|------|-------------|
| `package.json` | Scripts (`dev`, `build`, `start`, `lint`, `test`) and dependency manifest for Next.js, CopilotKit, GSAP, Radix/Base UI, Mermaid, QR generation, and testing utilities |
| `next.config.ts` | Next.js config with `output: 'standalone'` for Docker deployment |
| `tsconfig.json` | Strict TypeScript, bundler resolution, `@/*` path alias, excludes test files from app compilation |
| `components.json` | shadcn/ui config using `base-nova`, RSC support, and aliases rooted at `@/components` / `@/lib` |
| `eslint.config.mjs` | Flat ESLint config extending Next.js core-web-vitals and TypeScript rules |
| `postcss.config.mjs` | TailwindCSS 4 PostCSS plugin config |
| `Dockerfile` | Multi-stage Bun/Node Docker build targeting standalone Next.js output |
| `setup-tests.ts` | Bun test + JSDOM test bootstrap with jest-style polyfills and global mocks |
| `.env.local.example` | Public API base URL template |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `app/` | App Router pages, layouts, route groups, and the CopilotKit API route |
| `components/` | Feature folders (`dashboard`, `notifications`, `members`, `cash-out`, `finance`, `events`, …), each owning its `api/`, `types/`, `ui/`, `helpers/`, `hooks/` and `context/` |
| `lib/` | The shared layer: the `api/` and `types/` barrels, contexts, i18n, hooks, domain helpers, and the `ui/` design-system primitives package |
| `public/` | Static assets served by Next.js |

## For AI Agents

### Working In This Directory
- Read the current Next.js 16 docs before framework-specific edits
- Use `bun run dev`, `bun run build`, `bun run lint`, and `bun test` for local validation
- The root layout uses `Outfit` (`--font-outfit`), not PT Serif
- Root providers are composed via `components/AppProviders.tsx`
- Locale support is bilingual (`en`, `vi`) with Vietnamese as the document language and primary UX language
- Monetary values are integer VND amounts; display through `formatVnd()` only
- Ghost-member flows live under `(public)` and share the same typed API layer as authenticated pages
- Copilot surfaces span home/app pages plus `app/api/copilotkit/route.ts`

### Testing Requirements
- Run component/unit tests with Bun + Testing Library
- Keep critical tenant, payment, ghost-member, and settings flows covered
- Prefer Playwright for future E2E coverage of auth, share portal, and finance flows
- Verify GSAP-heavy pages remain test-safe through mocked animation APIs

### Common Patterns
- **Typed API layer**: pages/components should call the `lib/api/*` domain modules, not raw `fetch()` directly
- **Co-locate by feature**: a domain module belongs to the feature that owns it —
  `components/<feature>/api/`, `types/`, `ui/`, `helpers/`, `hooks/`, `context/`.
  `lib/api/index.ts` and `lib/types/index.ts` re-export them, so
  `from "@/lib/api"` keeps working; import the specific module
  (`@/components/members/api/member`) when the barrel would pull in an unrelated domain.
- **Provider layering**: `ThemeProvider` → `LocaleProvider` → `AuthProvider`
- **Route groups**: `(auth)` for login/register, `(app)` for authenticated product flows, `(public)` for ghost-member share flows
- **GSAP-first motion**: page and list transitions commonly use GSAP hooks or `useEffect`
- **Copilot integration**: tenant-aware copilot features are session-scoped and conditionally rendered
- **Local persistence**: theme, locale, auth tokens, last tenant, and panel states are persisted in storage/cookies

## Dependencies

### Internal
- `../backend/` — FastAPI backend consumed via typed frontend API wrappers
- `../PLAN.md` — architectural reference and schema/API intent
- `./app/AGENTS.md`, `./components/AGENTS.md`, `./lib/AGENTS.md` — deeper frontend area docs

### External
| Package | Purpose |
|---------|---------|
| `next`, `react`, `react-dom` | framework/runtime |
| `gsap` | animations |
| `@copilotkit/react-core`, `@copilotkit/react-ui`, `@copilotkit/runtime`, `@ag-ui/agno` | copilot runtime + agent integration |
| `@base-ui/react` | low-level UI primitives |
| `@radix-ui/react-*` | dropdown/select/separator/tabs/slot primitives |
| `lucide-react` | icons |
| `mermaid` | guide diagrams |
| `qrcode` | QR code generation |
| `recharts` | dashboard/report visualizations |
| `sonner` | toast notifications |
| `class-variance-authority`, `clsx`, `tailwind-merge`, `tw-animate-css`, `tailwindcss` | styling system |
| `@testing-library/react`, `@testing-library/jest-dom`, `jsdom` | test harness |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
