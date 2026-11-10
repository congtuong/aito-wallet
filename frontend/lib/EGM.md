# Lib (Shared Layer) Blueprint

## Overview

The frontend's shared infrastructure layer — the canonical integration point between UI code and backend/runtime state. Every cross-feature capability that is not tied to a single domain lives here: the typed HTTP client and its domain namespaces, the shared type contracts, the React context providers and browser-state helpers, the cross-feature hooks, the locale engine and its dictionaries, the motion tokens, the design-system package, the Copilot configuration, and the cross-feature helpers.

The organising rule is **domain ownership**: a module that only one feature uses belongs to that feature (`components/<feature>/api/`, `components/<feature>/types/`, `components/<feature>/ui/`). What remains here is what several features share. The barrels (`api/index.ts`, `types/index.ts`, `ui/index.ts`) re-export the relocated modules so consumers keep one stable import path.

## Subdirectories & Boundaries

- [api](./api/EGM.md) — the only sanctioned HTTP layer: `http.ts` (base URLs, auth headers, token storage, refresh-and-retry, `ApiError`) plus the local domain clients and the VND money formatter. Also re-exports the feature-owned clients through its barrel.
- [types](./types/EGM.md) — the type barrel: the locally-owned auth and enum types plus re-exports of every feature-owned type. Type-only; no runtime code.
- [context](./context/EGM.md) — React providers for theme and Copilot session, plus the `storage.ts` browser-state helpers that own the local-storage keys.
- [helpers](./helpers/EGM.md) — the per-tenant share-token storage, the guest (PIN) session detectors, the VND formatter re-export, and the navigation item configuration.
- [hooks](./hooks/EGM.md) — the shared React hooks: `useCachedFetch`, `useCurrentTenant`, `useTenantDashboardData`, `useFinanceActions`, `useNotifications`, `useEventsByMonth`, and the two GSAP animation hooks.
- [i18n](./i18n/EGM.md) — the locale engine (`createTranslator`, `isAppLocale`, `toIntlLocale`, the `AppLocale` / `Dictionary` / `I18nSchema` types) over the per-locale dictionaries in `locales/`.
- [motion](./motion/EGM.md) — the animation design tokens (`D`, `E`, `EXIT_RATIO`, `STAGGER`, `PRESETS`) and the `useGsapContext` helper that scopes and reverts GSAP tweens.
- [ui](./ui/EGM.md) — the design-system package barrel; re-exports the feature-owned primitives and owns the cross-feature primitives (`otp-input/`, `scroll-area/`, `member-initial-avatar/`) plus the `resolve-token-color.ts` colour utility.
- [copilot](./copilot/EGM.md) — the agent action registry (`COPILOT_ACTIONS`), the runtime URL / auth-header helpers, the panel visibility rules, and the chat attachment configuration.

## Global Invariants

- `api/` is the only place the frontend performs backend HTTP — the only sanctioned HTTP layer for domain requests. Ad-hoc `fetch` calls in pages or components are a contract violation — use a domain client. The one documented exception is the shared `useCachedFetch` primitive in `lib/hooks/`, which fetches a caller-supplied URL directly and is documented as such in [Hooks](./hooks/EGM.md).
- `types/` stays aligned with the backend schemas. Field names are snake_case and mirror the wire format exactly.
- Auth has two distinct session kinds — a normal user session and a guest (PIN) session — and the UI must tell them apart: guests are anchored to a tenant and are routed back to the tenant's PIN page, never to `/login`.
- `context/` owns the local-storage keys it writes (`courtpay_last_tenant_id`, `courtpay_pending_claim`, `copilot-session-id`, `courtpay.theme-mode`). A new persisted client-state key belongs to `context/storage.ts`, not to a component.
- The share token is per tenant and lives in the URL by design; it must never be stripped from the URL and must never leak across tenants.
- The pending account-creation claim carries the member's phone in local storage, never in the URL, and expires after one hour.
- The locale engine is synchronous and pure: missing keys fall back to `en`, then to the key string itself; a missing key never throws.
- Motion timing comes from the `motion/` tokens. Easings are cubic-bezier strings — `linear`, `bounce`, and `elastic` are banned — and GSAP contexts must be reverted on cleanup.
- UI primitives are themed exclusively through CSS custom properties; a theme switch must not require re-rendering a primitive.
- The `lib/` packages' own barrels (`api/index.ts`, `types/index.ts`, `ui/index.ts`, `i18n/index.ts`) use explicit named re-exports, so the public surface of each package is an explicit, reviewable list. The exceptions are the single-primitive in-package barrels — `ui/otp-input/`, `ui/scroll-area/`, `ui/member-initial-avatar/` — and the `i18n` type re-export (`export * from './types'`), each of which re-exports exactly one module and is documented in its own contract. A feature-owned primitive package barrel under `components/` re-exports its single implementation module (`export * from './<primitive>'`); each such barrel is documented in its own contract.
- A module that only one feature uses belongs to that feature. This directory holds only what several features share.

## Global Side Effects

- **Network**: the API layer talks to the main backend (`NEXT_PUBLIC_API_URL`) and the agents service (`NEXT_PUBLIC_AGENTS_URL`); the shared hooks call through those domain clients.
- **Storage**: `localStorage` is written by the API layer (`accessToken`, `refreshToken`), the context layer (`courtpay_last_tenant_id`, `courtpay_pending_claim`, `copilot-session-id`, `courtpay.theme-mode`), the share-token helper (`cp:share:<tenantId>`), and the Copilot panel helper (`copilot-panel-open`).
- **Cookies**: the API layer writes the `token` cookie; the share-token helper writes `cp_share_<tenantId>`.
- **Browser events**: the API layer dispatches `auth-token-updated` on `window` after a token write or clear.
- **Navigation**: a failed token refresh clears the session and redirects the browser to the registered logout destination.
- **DOM**: the theme provider writes `document.documentElement.dataset.theme` and animates `document.body` opacity on a theme switch; `resolve-token-color.ts` reads computed styles to resolve `oklch()` tokens to hex.
- **Animation**: GSAP tweens are created by the motion helpers and the animation hooks, writing inline styles that a CSS reduced-motion query cannot neutralise — the opt-out lives in `useGsapContext`.

## System Verification

- Run: `cd frontend && bun test`
