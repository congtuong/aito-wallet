# Phase 04 — Change-PIN + Rate Limit + Preview-Link

## Overview

- Priority: P2
- Status: Pending
- Effort: 1d
- Depends on: —
- Parallel-safe with: 01, 02

Three small backend additions to harden ghost portal auth.

## Architecture

```
POST /api/ghost/change-pin?share_token=
  body: {old_pin, new_pin}
  → ghost JWT required
  → verify old_pin, hash + store new_pin
  → rate-limited: 5/hr per member

POST /api/ghost/preview-link?share_token=
  body: {phone}
  → returns list of ghosts that WOULD auto-link given this phone+tenant
  → {matches: [{tenant_id, tenant_name, member_id, name, ghost_for: "1d"}]}

GET /api/ghost/rate-limit-status?share_token=
  → {verify_remaining, set_pin_remaining, change_pin_remaining}
```

Rate limit middleware applied to all `/api/ghost/*` endpoints:
- `verify`: 10/hr per IP
- `set-pin`: 10/hr per IP (already partial via JoinRateLimiter? verify)
- `change-pin`: 5/hr per member_id

## Files

### Create
- `backend/app/middleware/ghost_rate_limit.py`
- `backend/tests/test_ghost_rate_limit.py`
- `backend/tests/test_change_pin.py`
- `backend/tests/test_preview_link.py`

### Modify
- `backend/app/routers/ghost.py` — add `change-pin`, `preview-link`, `rate-limit-status`
- `backend/app/main.py` — register rate-limit middleware

## Implementation Steps

1. Add `GhostPortalLimiter` (slowapi-based or custom Redis/in-memory token bucket).
2. Apply to ghost router endpoints via `Depends(get_rate_limit)`.
3. `change-pin`: verify old_pin (bcrypt compare), hash new_pin, store, invalidate ghost JWT cache if any.
4. `preview-link`: query `TenantMember` where phone matches and `user_id IS NULL`; return list with tenant context.
5. Tests:
   - 11th `verify` in 1h → 429
   - `change-pin` with wrong old_pin → 401
   - `preview-link` returns ghosts across tenants (global scope)
6. Update `lib/api.ts`: `ghostApi.changePin`, `ghostApi.previewLink`.

## Todo

- [ ] Implement GhostPortalLimiter
- [ ] Add change-pin endpoint
- [ ] Add preview-link endpoint
- [ ] Wire rate limits
- [ ] Update frontend lib/api.ts
- [ ] Write tests

## Success Criteria

- 11th `verify` from same IP within 1h → 429.
- `change-pin` rejects wrong old PIN.
- `preview-link` returns ghosts that match given phone.
- Existing ghost tests still pass.

## Risk

| Risk | Mitigation |
|---|---|
| Rate limit storage choice (memory vs Redis) | Use Redis if `REDIS_URL` set, fallback to in-memory |
| Brute-force across IPs bypasses rate limit | Future: per-IP + per-phone combined; this phase = per-IP only |
| Preview-link leaks cross-tenant info | Returns only name + tenant_name; no PII beyond what's already in portal |

## Security

- PIN bcrypt-hashed (existing).
- Rate limit logs attempts to activity_log.
- Old PIN required for change.