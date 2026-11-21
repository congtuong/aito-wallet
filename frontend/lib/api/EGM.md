# API (HTTP Client & Domain Namespaces)

## Overview

The only sanctioned HTTP access layer for the frontend. `http.ts` owns the transport — base URLs, auth headers, token storage, refresh-and-retry, and error normalisation — and every domain client is a thin object of typed Promise-returning methods layered on top of it.

The barrel `index.ts` re-exports the transport primitives, the local domain clients, and the domain clients that now live with their feature (`components/<feature>/api/`). Consumers import from `@/lib/api` and never hand-roll a `fetch`.

`format.ts` holds the VND money formatter, which lives with the API layer because it is locale-driven state rather than a pure helper.

## Interface

Transport (`http.ts`):

- `request<T>(path: string, options?: RequestInit): Promise<T>` — authenticated request against the main API base.
- `agentsRequest<T>(path: string, options?: RequestInit): Promise<T>` — the same contract against the agents service base.
- `getAgentsBaseUrl(): string` — the configured agents origin (`''` when the
  service is reached through the same origin); used to explain routing
  failures instead of surfacing them as opaque 404s.
- `fetchAllPages<T>(fetchPage, { maxPages? })` (in `pagination.ts`) — walks
  every server page of a paginated list, bounded at 50 pages. Use it whenever a
  surface needs the whole collection (pickers, participant filters, the member
  portal); a first-page fetch silently hides everyone past the page size.
- `ApiError` — `Error` subclass carrying a numeric `status`; the name is `"ApiError"`.
- `PaginatedData<T>` — `{ items, total, page, page_size, pages }`; the standard paginated envelope.
- `getAccessToken(): string | null` — reads the access token.
- `getCookie(name: string): string | null` — reads a browser cookie.
- `setTokens(access: string, refresh?: string, options?: { skipEvent?: boolean })` — persists a token pair and notifies listeners.
- `setLogoutDestination(resolve: () => string): void` — registers where an unrecoverable session lands; defaults to `'/login'`.

Domain namespaces:

- `authApi` — `sendCode`, `verifyCode`, `resendCode`, `login`, `ghostLogin`, `me`, `forgotPassword`, `resetPassword` (`auth.ts`).
- `agentSessionApi` — `list`, `create` (`agent-session.ts`).
- `bankConfigApi` — `list` (`bank-config.ts`).
- `cashOutApi` — `list`, `create`, `get`, `update`, `delete`, `close`, `cancel`, `transferOwnership` (`cash-out.ts`).
- `noteApi` — `list`, `create`, `delete` (`note.ts`).
- `notificationApi` — `list`, `listGlobal`, `markRead`, `markReadGlobal`, `markAllRead`, `markAllReadGlobal`, `callAction` (`notification.ts`).
- `paymentApi` — `list`, `create`, `verify`, `reject`, `createBankTransferRequest`, `requestReview`, `approvePayment`, `rejectPayment` (`payment.ts`).
- `recurringApi` — `list`, `create`, `update`, `delete`, `toggle` (`recurring.ts`).
- `reportApi` — `summary` (`report.ts`).

Money formatting (`format.ts`):

- `formatVnd(amount: number | string | undefined): string` — locale-aware, zero-decimal VND with a trailing `₫`.
- `setMoneyLocale(locale: 'en' | 'vi'): void` — points the formatter at a locale; called by `LocaleProvider`.

Barrel (`index.ts`) — additionally re-exports the feature-owned domain clients: `activityApi`, `aiSettingsApi`, `bankListApi`, `eventApi`, `memberApi`, `settlementApi`, `shareTokenApi`, `telegramApi`, `tenantApi`, `tenantGroupApi`, `transferApi`, `userBankAccountApi`, `webhookSecretApi`; the types `ActivityListParams`, `PaginatedData`, `MemberListFilters`; and the helper `calculateLineItemsTotal`.

## Invariants

- **This package is the only place the frontend performs HTTP.** Ad-hoc `fetch` calls in pages or components are a contract violation.
- **Every JSON response under `/api` is enveloped**: `{"ok": true, "data": …}` or `{"ok": false, "error": {"code", "message", "fields"}}`. `request()`/`agentsRequest()` unwrap `data`, so call sites deal in payloads. A body without `ok` (a stale deployment) is passed through untouched.
- Every non-2xx response becomes an `ApiError(status, message, code)`; callers must handle it as an `Error` subclass. `message` is the envelope's human sentence (falling back to `code`, then the legacy `detail`/`message` shapes, then the raw body, then the status text); `code` is the stable discriminator (`email_taken`, `pin_required`, `email_not_verified`, `validation_error`, …) and is what new code should branch on.
- A 2xx body whose envelope says `ok: false` is treated as a failure — a wrapped error must never look like success.
- A `204 No Content` response resolves to `undefined` rather than throwing on an empty body.
- Identical GETs share one in-flight request and a 10-second completed-response cache; any write bumps the cache epoch and clears the completed cache. The in-flight key carries the epoch too, so a GET issued after a write starts a new request instead of joining one that began before it and would resolve with pre-write data (a pre-write response is also never cached).
- The access token is read from `localStorage.accessToken` first, then from the `token` cookie. The refresh token is read from `localStorage.refreshToken` first, then from the `refresh_token` cookie (the OAuth callback path only ever writes the cookie).
- A `401` triggers a single refresh-and-retry cycle — but only for non-auth endpoints. The auth paths (`/api/auth/login`, `/api/auth/register`, `/api/auth/refresh`, `/api/auth/forgot-password`, `/api/auth/reset-password`) are excluded, so a failed login never triggers a refresh loop.
- Concurrent `401`s share one in-flight refresh: the module-level `refreshPromise` is reused and reset afterwards, so a burst of parallel requests mints a single new token pair.
- A failed refresh clears the stored tokens and redirects the browser to `logoutDestination()`. Where that lands is a domain decision registered by the session owner — the transport does not decide, it only redirects.
- `setTokens` writes both `localStorage` and the `token` cookie, then dispatches an `auth-token-updated` window event so open tabs can react; `options.skipEvent` suppresses the event.
- The main API base is `NEXT_PUBLIC_API_URL` (empty string by default → same-origin relative paths); the agents base is `NEXT_PUBLIC_AGENTS_URL`. Both are read at module load.
- `Content-Type: application/json` is set on every request; a `Bearer` authorization header is added only when a token exists (a missing token is logged as a warning, not an error).
- Every domain method is typed end to end: request payload in, typed response out. A method that returns `Promise<void>` corresponds to a `DELETE` or a `204`.
- `formatVnd` renders VND with zero decimal places and the currency symbol trailing the amount (`"450.000 ₫"` in `vi`, `"450,000 ₫"` in `en`), matching the app's own copy convention.
- `formatVnd` returns `"0 ₫"` for a non-finite amount — it never throws on `undefined` or a malformed string.
- `setMoneyLocale` keeps the module-level locale in sync with `LocaleProvider`, so a plain `formatVnd()` call outside a React component still uses the right separators.

## Side Effects

- **Network**: `request` and `agentsRequest` issue `fetch` calls against the API and agents bases respectively.
- **Storage**: reads and writes `localStorage` keys `accessToken` and `refreshToken`; reads and writes the `token` cookie (`path=/`, `SameSite=Lax`, `Max-Age=0` on clear).
- **Browser events**: dispatches `auth-token-updated` on `window` after a token write or clear.
- **Navigation**: on a failed refresh it sets `window.location.href` to the registered logout destination, which reloads the application.
- **Console**: logs `[Auth] Token expired, refreshing...`, `[Auth] Refresh successful, retrying request:`, `[Auth] Refresh failed, logging out` (and the `[Auth/Agents]` variants of the same three messages), and warns `[API] No token found for request: <path>` (or `[API/Agents] …` on the agents service) when a request has no token.
- **Module state**: `logoutDestination` and `refreshPromise` are mutable module-level singletons; the money locale is a mutable module-level variable.

## Verification

- Run: `cd frontend && bun test`
