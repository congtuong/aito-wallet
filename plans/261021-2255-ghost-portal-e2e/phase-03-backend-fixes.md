---
title: "Phase 03 — Backend ghost-session fixes"
phase: 03
status: done
depends_on: []
---

# Phase 03 — Backend ghost-session fixes

## Goal
A ghost (PIN-only) member gets a session that works in the app shell, and
the share token is a real gate on PIN login.

## Changes
| File | Change |
|------|--------|
| `backend/app/schemas/auth.py` | `UserResponse` gains `is_ghost`, `member_id`, `tenant_id`, `role` (all optional — backward compatible) |
| `backend/app/shared/dependencies.py` | new `SessionContext` dataclass + `get_session_context` dependency: resolves a real user **or** a ghost member, enforcing `password_version` (user) and `tenant_id` + `member_auth_version` (ghost) |
| `backend/app/routers/auth.py` | `GET /api/auth/me` accepts a ghost session and describes the member row; `POST /api/auth/refresh` no longer crashes on a ghost token (`sub` is the member id → no user row) and returns `tenant_id`/`member_id`; `invalid_share_token` → 403 in `_GHOST_LOGIN_STATUS_MAP` |
| `backend/app/routers/tenants.py` | `GET /api/tenants` and `GET /api/tenants/{id}` accept a ghost session (own tenant only) |
| `backend/app/services/auth/ghost_login.py` | the `share_token` must equal the member's tenant share token; checked **after** the PIN so a caller without the PIN cannot use the error code to probe member ids |
| `backend/app/config.py` | `EMAIL_LOG_CODES` flag (default off) |
| `backend/app/services/auth/verification_service.py` | logs the verification code when the flag is on |
| `backend/app/services/auth/cleanup.py` | the ARQ job logs the code too, so the worker log carries it |

## Why the ordering matters
`share_token` validation after the PIN:
- correct PIN + wrong token → 403 `invalid_share_token` (the tenant's public
  door was rotated, so the session is refused);
- wrong PIN + wrong token → 401 `invalid_pin` (no information about the
  token, no member enumeration).

## Contract change worth flagging
A tenant with **no** share token has no public door, so PIN login is
refused for its members. Admins must mint a share token (the existing
rotate endpoint) for PIN login to work. This is the intended effect of
"rotation invalidates PIN login".

## Validation
```bash
cd backend && uv run pytest -q      # 493 passed
```
