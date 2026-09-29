<!-- Parent: ../../AGENTS.md -->
<!-- Generated: 2026-09-29 -->

# (public) Route Group — Ghost-Member Share Portal

## Purpose

Route group for the unauthenticated ghost-member share portal. Visitors
arrive via `/t/{tenantId}/share/{token}` — the token authorizes a scoped,
read-mostly view of the tenant (event list, balances, settle actions).
Layout is intentionally minimal: no sidebar, no copilot surface, no
authenticated-only chrome.

## Key Files

| File            | Description                                                                                                                                                                                                                                                                                                       |
| --------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `layout.tsx`    | Public shell — wraps children in `<main id="main">`, renders `LocaleToggle` + `ThemeToggle` in a top-right floating dock. No `AuthProvider` requirement; tokens travel via cookie / URL param                                                                                                                     |
| `t/[tenantId]/share/page.tsx` | Ghost portal landing — validates the share token, surfaces group identity, and links to `/share/dashboard` and `/share/events/[id]`                                                                                                                                                                     |

## Subdirectories

| Directory                  | Purpose                                                                                                                              |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| `t/[tenantId]/share/`      | Ghost-member entry. All routes here require a valid share token in the URL                                                            |
| `t/[tenantId]/share/dashboard/` | Read-only financial snapshot — balances, recent activity, settle-now CTA (no admin actions)                                                                                              |
| `t/[tenantId]/share/events/[id]/` | Public event detail — line items + payment/QR actions scoped to the ghost member's obligations                                                                                          |

## For AI Agents

### Working In This Directory

- `(public)` MUST NOT import from `AuthProvider` — these pages are reachable by users without an account
- The share token is the authorization primitive. Treat it like a short-lived JWT: never log it, never put it in `localStorage`, only round-trip it via cookie or URL param
- Token lifecycle is managed by `lib/api.ts` share helpers (`shareApi.view`, `shareApi.settle`) — never call `tenantApi.*` from this group
- `layout.tsx` is a Client Component (uses `LocaleToggle` / `ThemeToggle`); pages can be either, but most are Client because they fetch on mount
- Error / loading / not-found boundaries all live in this folder (see W1.2c)
- The 404 here is "share link expired" — never redirect to `/login` from a not-found, that breaks the share flow

### Testing Requirements

- Test token validation paths: missing token → 404 (not redirect), expired token → 404 with expired message
- Test that authenticated API helpers (`tenantApi.*`, `memberApi.*`) are NOT called from these pages
- Test that share routes refuse to render the authenticated shell
- Test settlement actions — ghost members can only settle their own obligations, never someone else's

### Common Patterns

- **Token-first data fetching**: `useEffect` reads token from `useParams()` or cookie, then calls `shareApi.*`
- **Card-on-glass hero**: most pages start with a translucent hero over the shared luminous background, then content cards below
- **Settlement QR**: ghost members can generate their own settle QR via `SettlementQrModal` with the share token, NOT the user's auth token

## Dependencies

### Internal

- `../../lib/api.ts` — `shareApi.*` helpers (token-scoped)
- `../../lib/locale-context.tsx` — translation hook
- `../../lib/theme-context.tsx` — light/dark/system theme
- `../../components/SettlementQrModal.tsx` — QR rendering
- `../../components/events/*` — event list + detail cards (used in read-only mode)
- `../../components/ui/button.tsx`, `card.tsx`, `badge.tsx` — primitives

### External

| Package           | Purpose                                       |
| ----------------- | --------------------------------------------- |
| `next/link`       | in-page navigation (no SPA nav outside share) |
| `next/navigation` | `useParams()` to read tenantId + token         |
| `qrcode`          | settlement QR generation                      |
| `sonner`          | toast feedback on settle actions              |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
