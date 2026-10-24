<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Lib (Shared Utilities)

## Purpose
Shared frontend infrastructure: typed API access, auth/locale/theme/session contexts, domain helpers, i18n, storage, and reusable hooks. This directory is the canonical integration layer between UI code and backend/runtime state.

## Key Files
| File | Description |
|------|-------------|
| `api/` | The API **barrel** — `index.ts` re-exports the per-domain clients that now live with their feature (`components/<feature>/api/`). `http.ts` (token/cookie handling, `ApiError`, the request helpers) and `format.ts` stay here: they are used by every domain |
| `types/` | The types **barrel** — `index.ts` re-exports the per-domain types that now live with their feature (`components/<feature>/types/`). `enums.ts` and `auth.ts` stay here: they are used by every feature |
| `ui/` | Design-system package — shadcn/base-UI primitives (button, card, dialog, dropdown-menu, input, label, select, table, tabs, sheet, side-panel, OTP/PIN inputs, QR modal, pagination controls). `ui/index.ts` is the package barrel |
| `context/` | React context providers and browser-state helpers used across features — `theme-context.tsx` + `theme-mode.ts` (`light`/`dark`/`system` resolution), `copilot-session-context.tsx` (Copilot session lifecycle and current session state), `storage.ts` (last-tenant persistence). A context that only one feature uses lives in that feature: `components/cash-out/context/auth.tsx`, `components/members/context/locale-context.tsx`, `components/parts/context/quick-action-context.tsx` |
| `copilot/` | Copilot feature configuration and registry — `copilot-actions.tsx` (centralized action registry), `copilot.ts` (runtime URL and auth-header helpers), `copilot-panel.ts` (panel visibility/storage helpers), `copilot-chat-config.ts` (chat attachment configuration) |
| `helpers/` | Helpers used across features — `format.ts` (VND formatter), `ghost-session.ts`, `share-token.ts`, `nav-config.ts`, `utils.ts` (shared `cn()`). A helper that only one feature uses lives in that feature: `components/cash-out/helpers/`, `components/members/helpers/`, `components/finance/helpers/`, `components/settings/helpers/` |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `context/` | React context providers and browser-state helpers used across features (`theme-context.tsx`, `theme-mode.ts`, `copilot-session-context.tsx`, `storage.ts`) |
| `copilot/` | Copilot feature configuration and registry (`copilot-actions.tsx`, `copilot.ts`, `copilot-panel.ts`, `copilot-chat-config.ts`) |
| `helpers/` | Helpers used across features (`format.ts`, `ghost-session.ts`, `share-token.ts`, `nav-config.ts`, `utils.ts`) |
| `hooks/` | Cross-feature hooks (`use-cached-fetch`, `use-current-tenant`, `use-events-by-month`, `use-finance-actions`, `use-notifications`, `use-tenant-dashboard-data`). A hook one feature uses lives in that feature: `components/events/hooks/`, `components/finance/hooks/`, `components/motion/hooks/`, `components/share/hooks/` |
| `i18n/` | Locale engine, schema types, and per-locale dictionaries (`en`, `vi`) including app, dashboard, guide, ghost, settlement, quickaction, etc. |
| `ui/` | Design-system package — shadcn/base-UI primitives consumed via `@/lib/ui/*`; `ui/index.ts` is the package barrel |
| `__tests__/` | Utility-level tests |

## For AI Agents

### Working In This Directory
- `api/` is the only supported place for frontend HTTP access; avoid ad-hoc fetch logic in pages/components
- Auth uses separate normal and ghost-token flows; share pages rely on `ghostAccessToken`
- `context/auth.tsx` and `api/http.ts` coordinate token refresh/storage through events and cookies
- `types/` must stay aligned with backend schemas and route behavior
- `lib/i18n/types.ts` currently understates the runtime namespaces; keep docs/schema expectations aligned when i18n domains expand
- Copilot session state, panel visibility, and runtime URL logic are intentionally split across dedicated modules

### Testing Requirements
- Test API helpers and domain utilities with Bun
- Test auth/locale/theme/session contexts when their public behavior changes
- Test pagination and animation hooks in isolation
- Test ghost-token behavior and settlement helpers when modifying share/public flows
- Test i18n utilities and schema coverage when adding namespaces or dictionaries

### Common Patterns
- **API object pattern**: one object per domain with typed Promise-returning methods
- **Error normalization**: non-OK responses become `ApiError(status, message)`
- **Token-aware requests**: request helpers read from localStorage/cookies and support refresh flow
- **Context hooks**: each provider exports a narrow `use*()` hook for consumption
- **Type naming**: `*Request`, `*Response`, `*Create`, `*Update`, plus string-literal unions for enums
- **Hook naming**: hooks live under `hooks/` and follow `use-*.ts` conventions

## Dependencies

### Internal
- `../app/` — route components consume APIs, contexts, hooks, and dictionaries from here
- `../components/` — UI components consume helpers/types from here

### External
| Package | Purpose |
|---------|---------|
| `react` | contexts and hooks |
| `clsx` + `tailwind-merge` | `cn()` utility |
| `gsap` | animation hooks |
| `@copilotkit/react-core` | copilot action/runtime integration |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
