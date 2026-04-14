<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-13 -->

# Lib (Shared Utilities)

## Purpose
Shared utilities, API client, authentication context, and TypeScript type definitions used across the entire frontend. This is the canonical source for all API communication, type safety, and authentication state.

## Key Files
| File | Description |
|------|-------------|
| `api.ts` | Centralized API client with JWT auth. Defines `request<T>()` wrapper that injects Bearer token from localStorage, handles errors via `ApiError` class, and returns typed responses. Exports domain API objects: `authApi`, `tenantApi`, `memberApi`, `paymentApi`, `cashOutApi`, `noteApi`, `transferApi`, `recurringApi`, `reportApi`, `notificationApi`, `activityApi`. Also exports `formatVnd()` helper |
| `auth.tsx` | React Context for authentication. `AuthProvider` wraps the app, manages `user`/`token`/`isLoading` state, persists token in localStorage, auto-fetches user profile on mount. Exports `useAuth()` hook with `{ user, token, isLoading, login, register, logout }` |
| `types.ts` | TypeScript type definitions matching backend API schemas. Covers Auth, Tenants, Members, Payments, Cash Outs (with Notes), Transfers, Recurring, Notifications, Reports, and Activity Log. Defines enums: `CashOutCategory`, `SplitType`, `CashOutStatus`, `MemberRole` |
| `utils.ts` | Utility functions — currently only `cn()` (className merger using `clsx` + `tailwind-merge`) used by shadcn/ui components |

## Subdirectories
_None_

## For AI Agents

### Working In This Directory
- **`api.ts`** is the single source of truth for all backend communication — never use raw `fetch()` in page/component files
- Base URL: `process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'`
- Auth token is stored in `localStorage` under key `'token'`; the `request()` function reads it on every call
- `ApiError` has `status` (number) and `message` (string) — catch it in components for user-friendly error handling
- All monetary amounts are VND integers — use `formatVnd()` for display, never convert to float
- **`types.ts`** must stay in sync with the backend Pydantic schemas — when the backend adds/changes fields, update this file
- **`auth.tsx`** must be used as a wrapper in the root layout — `useAuth()` throws if used outside `AuthProvider`
- API objects follow a consistent pattern: methods accept typed parameters and return typed Promises
- Some endpoints use query parameters for auth context (e.g., `tenant_id`, `created_by`, `verifier_id`) rather than request body — check the API method signatures carefully

### Testing Requirements
- Test `formatVnd()` with positive, negative, and zero values
- Test `request()` error handling: network errors, 401, 403, 404, 500
- Test `AuthProvider` login/register/logout flow
- Test `useAuth()` throws when used outside provider
- Test type definitions compile against sample API responses

### Common Patterns
- **API object pattern**: Each domain has its own object (e.g., `cashOutApi`) with typed CRUD methods
- **Token injection**: `request()` automatically adds `Authorization: Bearer <token>` header when token exists
- **Error handling**: `ApiError(status, message)` is thrown on non-ok responses; `204 No Content` returns `undefined`
- **Type naming**: `*Request` for API inputs, `*Response` for API outputs, `*Create`/`*Update` for mutation payloads
- **Enum types**: Use string literal unions (`type SplitType = 'equal' | 'custom' | 'percentage'`) not TypeScript enums

## Dependencies

### Internal
- `../components/` — Components consume API functions and types from this directory
- `../app/` — Pages call API functions and use `useAuth()` hook

### External
| Package | Purpose |
|---------|---------|
| `react` | Context, hooks for `auth.tsx` |
| `clsx` + `tailwind-merge` | `cn()` utility in `utils.ts` |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
