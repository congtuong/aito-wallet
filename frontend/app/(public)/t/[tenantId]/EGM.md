# Public Tenant Scope

## Overview
The tenant-scoped part of the public route group. Everything under this
prefix is reachable without an account; the share token in the URL is the
authorization primitive, and the tenant id scopes what the token unlocks.

## Subdirectories & Boundaries
- [Share](./share/EGM.md) — the `/t/{tenantId}/share` landing page and the
  PIN sign-in page beneath it.
