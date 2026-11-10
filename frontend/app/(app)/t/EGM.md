# Tenant Scope

## Overview
The tenant-scoped part of the authenticated route group. Everything under
this prefix is bound to one group: the tenant id comes from the URL and
every API call is scoped to it.

Two entry points sit under this prefix — `/t/new` (creating a group) and
`/t/{tenantId}` (the redirect shim for a bare tenant URL) — with the
per-tenant pages one level deeper still.

## Subdirectories & Boundaries
- [New](./new/EGM.md) — the `/t/new` form that creates a group and routes the
  new owner into Telegram-link onboarding.
- [Tenant](./[tenantId]/EGM.md) — the `/t/{tenantId}` routes: the
  redirect shim plus the dashboard, finance, calendar, members, settings,
  activity, chat, and Telegram-link pages.
