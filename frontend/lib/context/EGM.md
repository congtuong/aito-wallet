# Context (React Providers & Browser State)

## Overview

The cross-feature React state layer: a theme provider, a Copilot session provider, and the browser-storage helpers that persist small pieces of client state between navigations.

Each provider exports a narrow consumer hook (`useTheme`, `useCopilotSession`) that throws when used outside its provider — a deliberate fail-fast so a missing provider is a loud error instead of a silent `undefined` dereference.

`storage.ts` is not a React module: it is the persistence layer used by both the providers and the feature code, and it is the single owner of the local-storage keys the app writes.

## Interface

Theme (`theme-mode.ts`, `theme-context.tsx`):

- `ThemeMode` — `'light' | 'dark' | 'system'` (`theme-mode.ts`).
- `EffectiveTheme` — `'light' | 'dark'` (`theme-mode.ts`).
- `resolveEffectiveTheme(mode: ThemeMode, prefersDark: boolean): EffectiveTheme` — resolves `'system'` against the OS preference (`theme-mode.ts`).
- `ThemeProvider({ children })` — the provider; owns the mode, the OS-preference subscription, and the theme-switch animation (`theme-context.tsx`).
- `useTheme()` — returns `{ mode, theme, setMode }`; throws `"useTheme must be used within ThemeProvider"` outside the provider (`theme-context.tsx`).

Copilot session (`copilot-session-context.tsx`):

- `CopilotSessionProvider({ children, tenantId })` — owns the current session id, the session list, and the loading flag (`copilot-session-context.tsx`).
- `useCopilotSession()` — returns `{ sessionId, setSessionId, sessions, loading, refreshSessions, createNewSession }`; throws `"useCopilotSession must be used within a CopilotSessionProvider"` outside the provider (`copilot-session-context.tsx`).

Storage (`storage.ts`):

- `STORAGE_KEYS` — `{ LAST_TENANT_ID: 'courtpay_last_tenant_id', PENDING_CLAIM: 'courtpay_pending_claim' }` (`storage.ts`).
- `PendingClaim` — `{ phone, name, tenantId, savedAt }`; the member awaiting account creation (`storage.ts`).
- `PENDING_CLAIM_TTL_MS` — `60 * 60 * 1000` (one hour) (`storage.ts`).
- `saveLastTenantId(tenantId)` / `getLastTenantId()` / `clearLastTenantId()` (`storage.ts`).
- `savePendingClaim(claim)` / `getPendingClaim()` / `clearPendingClaim()` (`storage.ts`).

## Invariants

- `useTheme()` and `useCopilotSession()` must throw when their provider is absent — the error is the contract, not an accident.
- `ThemeMode` is `'light' | 'dark' | 'system'`; only these three values are read back from storage. Any other stored value falls back to `'system'`.
- The effective theme is `'light' | 'dark'` only — `'system'` is a mode, never an effective theme.
- The provider writes the effective theme to `document.documentElement.dataset.theme` on every change; the CSS layer keys off that attribute, so the write must not be skipped.
- The stored theme mode lives under `courtpay.theme-mode` and is written only when the mode actually changes.
- The theme-switch animation is played only when the effective theme actually changes. When `mode` changes but the resolved theme does not (e.g. `'light'` → `'system'` while the OS is light), the mode is set immediately with no flash.
- The OS `prefers-color-scheme` listener is registered on mount and removed on unmount; the provider must not leak the subscription.
- `resolveEffectiveTheme` is a pure function — it never reads the media query itself.
- The Copilot session id is persisted to `localStorage['copilot-session-id']` and is removed (not left as an empty string) when the id is cleared.
- The session list is loaded from `agentSessionApi.list(tenantId)` and is refreshed whenever `tenantId` changes; with no `tenantId` the provider does nothing.
- A failing session load is logged and swallowed — it must not break the surrounding tree.
- `createNewSession` creates a session named `"New Conversation"`, selects it, refreshes the list, and returns the new id; a failure is logged and re-thrown.
- All `storage.ts` functions are no-ops during server rendering (`typeof window === 'undefined'`): they must never throw in SSR, and the getters return `null`.
- `getPendingClaim()` returns `null` for a missing, expired (older than `PENDING_CLAIM_TTL_MS`), or corrupt entry — and it deletes the bad entry on the way out, so a corrupt value cannot break the registration page.
- `savePendingClaim` stamps `savedAt` itself; the caller supplies only `phone`, `name`, and `tenantId`.
- The pending claim carries the phone in local storage, never in the URL — a phone number in the address bar leaks into browser history and into URL logs.
- A pending claim belongs to one tenant: a claim from another group must be ignored by the caller, so the phone cannot leak into an unrelated signup.

## Side Effects

- **Storage**: reads and writes `localStorage` keys `courtpay.theme-mode`, `copilot-session-id`, `courtpay_last_tenant_id`, and `courtpay_pending_claim`.
- **DOM**: writes `document.documentElement.dataset.theme`; animates `document.body` opacity during a theme switch.
- **Media query**: subscribes to `(prefers-color-scheme: dark)` change events and removes the subscription on unmount.
- **Animation**: runs a GSAP timeline that fades `document.body` to 0.8 opacity and back when the effective theme changes.
- **Network**: `refreshSessions` and `createNewSession` call `agentSessionApi.list` / `agentSessionApi.create` through the `@/lib/api` layer.
- **Console**: logs `"Failed to load copilot sessions:"` and `"Failed to create new session:"` on failure.
- **Module state**: the theme mode and the Copilot session id are held in React state, mirrored to storage by effects.

## Verification

- Run: `cd frontend && bun test`
