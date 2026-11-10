# Group Picker (`/t/new`)

## Overview
The standalone screen between sign-in and a group. It has two jobs, in order:
pick a group the user already belongs to, or join one with an invite link /
invite code. Creating a group is a third, secondary job behind a disclosure.

It lives in the `(public)` route group so it renders without the app shell
(sidebar, copilot rail). `/t/**` is still cookie-gated by `middleware.ts`, so
an anonymous visitor is redirected to `/login?next=/t/new`.

## Interface
- `NewTenantPage` — default export. Loads the tenant list once on mount (and
  on retry); owns nothing else.
- `YourGroups` — the picker list: one row per tenant, linking to
  `/t/{id}/dashboard`. Renders loading skeletons, an error state with retry,
  and an empty state.
- `JoinGroup` — one field that accepts either a share link or an invite code.
  `parseShareLink` (in `lib/helpers/share-link.ts`) decides which; anything
  that is not a share URL is sent as an invite code.
- `CreateGroup` — the create form inside a `<details>` disclosure (name,
  optional 6-digit PIN).

## Invariants
- The join field sends `{share_token, tenant_id}` when it parses as a share
  link, and `{invite_code}` (upper-cased, trimmed) otherwise.
- `400 pin_required` reveals the PIN step; the parsed request is kept so the
  retry resends exactly what the first attempt sent.
- A wrong PIN keeps the PIN step open with an empty field — the link is still
  valid. Every other failure drops back to the link field.
- `400 Already a member` opens the tenant when the share link named it, and
  reloads the list otherwise (an invite code carries no tenant id).
- `403 email_not_verified` routes to `/verify-email`; `429` reports the
  one-hour join lockout; `5xx` reports a server failure rather than blaming
  the pasted code.
- The create form keeps its old contract: name is trimmed and required, the
  PIN is optional but must be exactly 6 digits, success routes through
  `/t/{id}/telegram-link`.

## Side Effects
- `GET /api/tenants` on mount and retry.
- `POST /api/tenants/join` for the join paths, `POST /api/tenants` for create.
- Navigation to `/t/{id}/dashboard` (join / already-member) or
  `/t/{id}/telegram-link` (create), each followed by `router.refresh()`.

## Verification
- Run: `cd frontend && bun test` (page + `lib/helpers/__tests__/share-link.test.ts`).
