# Auth Context

## Overview
The application session provider. It owns the access/refresh token pair, the
current user, the sign-in / sign-up flows, and the logout redirect policy. It
lives under `cash-out/context` because the expense flow was the first consumer
of the two-step sign-up, but every feature reads the session from here.

## Interface
- `AuthProvider` — provider component; wraps children and publishes the session
  API.
- `useAuth` — hook that returns the session API; throws when used outside the
  provider.
- Session API surface:
  - `user: UserResponse | null`, `accessToken: string | null`,
    `refreshToken: string | null`, `isLoading: boolean`,
    `hasCheckedSession: boolean`
  - `login(email, password): Promise<void>`
  - `register(email, password, name, phone?, options?)` — deprecated legacy
    registration path kept for backward compatibility
  - `sendCode({ email, name }): Promise<void>` — step 1 of the two-step sign-up
  - `verifyCode(input): Promise<AuthResponse>` — step 2 of the two-step sign-up
  - `saveSession(response): Promise<void>`
  - `logout(): void`

## Invariants
- The session is read from `localStorage` (`accessToken`, `refreshToken`), which
  the server cannot read. During hydration React reuses the server state, so
  `user` is `null` while `isLoading` is already `false`.
- `hasCheckedSession` is the flag a route guard must wait for: it becomes true
  only after the client has read the stored session and settled it (either
  `/api/auth/me` returned or there was no token). Treating "no user yet" as
  "not signed in" bounces a signed-in reader to the login page on every full
  page load.
- `logout` is idempotent: it clears both token keys from `localStorage` and
  drops the in-memory user. No user record is persisted client-side, so there
  is nothing else to clear.
- The provider registers the logout destination through
  `setLogoutDestination` so the HTTP transport redirects a guest (PIN) session
  to the tenant share portal instead of `/login` — a guest session is anchored
  to a tenant, not to a `users` row, and the login form would strand them.
- The provider is mounted above the whole app by `AppProviders`.

## Side Effects
- Reads and writes `accessToken` / `refreshToken` in `localStorage`.
- Performs network calls: `/api/auth/me` on mount to restore the session,
  `/api/auth/login`, the two-step sign-up endpoints
  (`/api/auth/register/send-code`, `/api/auth/register/verify-code`,
  `/api/auth/register/resend-code`), and the session save/logout calls.
- Registers a module-level logout-destination callback with the shared HTTP
  transport, so the redirect target applies to every API client.

## Verification
- Run: `cd frontend && bun test`
