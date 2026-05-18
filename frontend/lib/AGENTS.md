<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Lib (Shared Utilities)

## Purpose
Shared frontend infrastructure: typed API access, auth/locale/theme/session contexts, domain helpers, i18n, storage, and reusable hooks. This directory is the canonical integration layer between UI code and backend/runtime state.

## Key Files
| File | Description |
|------|-------------|
| `api.ts` | Central API client with token/cookie handling, `ApiError`, VND formatter, and domain APIs including auth, tenants, members, payments, cash-outs, notes, transfers, settlements, recurring expenses, notifications, reports, activities, user bank accounts, webhook secret, AI settings, Telegram, bank config/list, ghost portal, and agent sessions |
| `auth.tsx` | Auth context — manages access/refresh tokens, user bootstrap, login/register/logout, and sync with token updates |
| `types.ts` | Source of truth for frontend request/response types across auth, tenant, member, cash-out, transfer, settlement, notifications, AI, Telegram, ghost, and copilot session domains |
| `locale-context.tsx` | Locale context and translator wiring |
| `theme-context.tsx` | Theme mode context (`light` / `dark` / `system`) |
| `copilot-session-context.tsx` | Copilot session lifecycle and current session state |
| `storage.ts` | Last-tenant persistence helpers |
| `cash-out-helpers.ts` | Cash-out line item building, validation, totals, share extraction, participant helpers |
| `bank-transfer.ts` | Bank-account utilities and QR-transfer support helpers |
| `settlement-transfers.ts` | Settlement transfer filtering/aggregation logic |
| `tenant-member.ts` | Current tenant-member resolution helper |
| `copilot-actions.tsx` | Centralized Copilot action registry |
| `copilot-panel.ts` | Copilot panel visibility/storage helpers |
| `copilot-chat-config.ts` | Copilot chat attachment configuration |
| `copilot.ts` | Copilot runtime URL and auth-header helpers |
| `env.ts` | Environment helpers |
| `utils.ts` | Shared `cn()` utility |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `hooks/` | Custom hooks: `use-paginated-data`, `use-list-animation`, `use-initial-animation` |
| `i18n/` | Locale engine, schema types, and per-locale dictionaries (`en`, `vi`) including app, dashboard, guide, ghost, settlement, quickaction, etc. |
| `__tests__/` | Utility-level tests |

## For AI Agents

### Working In This Directory
- `api.ts` is the only supported place for frontend HTTP access; avoid ad-hoc fetch logic in pages/components
- Auth uses separate normal and ghost-token flows; share pages rely on `ghostAccessToken`
- `auth.tsx` and `api.ts` coordinate token refresh/storage through events and cookies
- `types.ts` must stay aligned with backend schemas and route behavior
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
