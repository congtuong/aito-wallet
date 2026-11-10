# Public Tenant Routes

## Overview
The tenant-scoped routes of the public route group. They mirror the shape of
the authenticated `/t/` tree, but they are reachable without a session — the
share token in the URL is what authorizes the visitor.

## Subdirectories & Boundaries
- [Tenant](./[tenantId]/EGM.md) — the `/t/{tenantId}` public routes,
  currently the share portal and its PIN sign-in.
