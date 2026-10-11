# Phase 01 — Backend: Phone-Match Lookup

## Context Links

- `backend/app/services/members/service.py:159` — existing `auto_link_ghost`
  (scans all tenants for ghost match). We add a read-only variant.
- `backend/app/services/tenants/service.py:100-116` — tenant-scoped ghost-match
  inside `join()`. We add a global (any tenant) read-only variant.
- `backend/app/routers/ghost.py:195-228` — `preview-link` (cross-tenant ghost
  preview, share-token gated). Reference for shape.
- `backend/app/utils/phone.py` — `normalize_or_none` for E.164.
- `backend/app/shared/dependencies.py:133-155` — `verify_share_token` dep.
- `backend/app/middleware/ghost_rate_limit.py` — extend with new bucket.
- `backend/app/schemas/ghost.py` — schemas for ghost endpoints (reuse style).

## Overview

- **Priority:** P2
- **Status:** Pending
- **Description:** Add anonymous endpoint
  `POST /api/join/check-phone` that, given a tenant-scoped `share_token`,
  looks up ghost members across all tenants for the supplied phone and
  returns a public-safe shape (tenant_id, tenant_name, member_id, name,
  has_pin). Wire rate limiting and schema. TDD: tests first.

## Key Insights

- The existing `preview-link` endpoint (`ghost.py:195`) is the closest
  cousin. It is share-token-gated, returns `{ matches: [...] }`. We follow
  the same shape but only need phone (the share_token implies tenant access).
- Ghost match must respect **all** tenants the phone is registered in —
  not only the tenant whose QR was scanned — so the user can pick.
- `share_token` rotation already invalidates all QR URLs (decision is
  locked).
- Rate-limit: 10/hr per IP for phone-match (reuse `GhostPortalLimiter`
  with new action key `join_phone_match`).

## Requirements

### Functional
1. Endpoint accepts `{ phone: str }` body and `tenant_id` + `share_token`
   query params.
2. Returns `{ matches: [{ tenant_id, tenant_name, member_id, name, has_pin }] }`.
3. Empty list when no ghost match.
4. Invalid `share_token` → 401 (delegate to existing dep).
5. Rate-limited: 11th call per IP per hour → 429.
6. Phone is normalized via `normalize_or_none`; unparseable phones still
   return empty list (do not 400 — anti-enum).

### Non-Functional
- One router file (`join.py`), one schema file (`join.py`), one service file
  (`services/join/service.py`).
- No DB schema change.
- All async, type-annotated.

## Architecture

```
Anonymous request
   │
   ▼
verify_share_token (shared/dependencies.py)
   │  validates share_token matches tenant_id; 401 on mismatch
   ▼
GhostPortalLimiter.check("join_phone_match", client_ip, 10, 3600)
   │  429 on overflow
   ▼
JoinService.find_ghosts_by_phone(phone) -> list[GhostMatchDTO]
   │  SELECT TenantMember JOIN Tenant WHERE phone=normalized AND user_id IS NULL
   │  AND archived_at IS NULL
   ▼
Response: { matches: [...] }
```

### SOLID

- **SRP:** `JoinService` owns cross-tenant phone-match logic. Router is a thin
  transport adapter.
- **OCP:** Adding new match criteria (e.g. email) requires extending the
  service, not the router.
- **DIP:** Router depends on `JoinService` only via constructor injection.

## Related Code Files

### Create

- `backend/app/schemas/join.py` — `JoinPhoneCheckRequest`,
  `JoinGhostMatch`, `JoinPhoneCheckResponse`.
- `backend/app/services/join/__init__.py` — package marker.
- `backend/app/services/join/service.py` — `JoinService` class with
  `find_ghosts_by_phone(phone: str) -> list[GhostMatchDTO]`.
- `backend/app/routers/join.py` — `POST /api/join/check-phone` endpoint.
- `backend/tests/test_join_qr.py` — TDD: 7 test cases listed below.

### Modify

- `backend/app/middleware/ghost_rate_limit.py` — add `check_phone_match()`
  + `JOIN_PHONE_MATCH_LIMIT/WINDOW` constants.
- `backend/app/main.py` — include `app.routers.join.router`.

## Tests Before (TDD — write first, confirm RED)

File: `backend/tests/test_join_qr.py`

```python
class TestJoinPhoneCheck:
    async def test_no_match_returns_empty_list(...)
    async def test_single_tenant_match_returns_match(...)
    async def test_multi_tenant_match_returns_all(...)
    async def test_archived_ghost_excluded(...)
    async def test_promoted_user_excluded(...)
    async def test_invalid_share_token_returns_401(...)
    async def test_eleventh_call_per_ip_returns_429(...)
```

Run after writing:
```bash
cd backend && pytest tests/test_join_qr.py -v
```
Expect RED (no implementation yet). Confirm each test fails for the right
reason (404 for missing endpoint, 500 for missing service import).

## Implementation Steps

1. **Add rate-limit bucket.** Extend
   `backend/app/middleware/ghost_rate_limit.py`:
   ```python
   JOIN_PHONE_MATCH_LIMIT = 10
   JOIN_PHONE_MATCH_WINDOW = 3600

   def check_phone_match(client_ip: str) -> bool:
       return limiter.check("join_phone_match", client_ip, JOIN_PHONE_MATCH_LIMIT, JOIN_PHONE_MATCH_WINDOW)
   ```

2. **Add schemas.** `backend/app/schemas/join.py`:
   ```python
   class JoinPhoneCheckRequest(BaseModel):
       phone: str

   class JoinGhostMatch(BaseModel):
       tenant_id: uuid.UUID
       tenant_name: str
       member_id: uuid.UUID
       name: str
       has_pin: bool

   class JoinPhoneCheckResponse(BaseModel):
       matches: list[JoinGhostMatch]
   ```

3. **Add `JoinService`.** `backend/app/services/join/service.py`:
   ```python
   class JoinService:
       def __init__(self, db: AsyncSession): ...
       async def find_ghosts_by_phone(self, phone: str) -> list[JoinGhostMatch]:
           normalized = normalize_or_none(phone)
           if not normalized:
               return []
           stmt = (
               select(TenantMember, Tenant.name)
               .join(Tenant, TenantMember.tenant_id == Tenant.id)
               .where(
                   TenantMember.phone == normalized,
                   TenantMember.user_id.is_(None),
                   TenantMember.archived_at.is_(None),
               )
           )
           rows = (await self.db.execute(stmt)).all()
           return [
               JoinGhostMatch(
                   tenant_id=m.tenant_id,
                   tenant_name=tenant_name,
                   member_id=m.id,
                   name=m.name,
                   has_pin=m.has_pin,
               )
               for m, tenant_name in rows
           ]
   ```

4. **Add router.** `backend/app/routers/join.py`:
   ```python
   router = APIRouter(prefix="/api/join", tags=["join"])

   @router.post("/check-phone", response_model=JoinPhoneCheckResponse)
   async def check_phone(
       data: JoinPhoneCheckRequest,
       request: Request,
       tenant_id: uuid.UUID,
       share_token: uuid.UUID,
       _tenant: Annotated[Tenant, Depends(verify_share_token)],
       db: Annotated[AsyncSession, Depends(get_db)],
   ):
       if not check_phone_match(_client_ip(request)):
           raise HTTPException(429, "Too many attempts. Try later.")
       matches = await JoinService(db).find_ghosts_by_phone(data.phone)
       return JoinPhoneCheckResponse(matches=matches)

   def _client_ip(request: Request) -> str:
       return request.client.host if request.client else "unknown"
   ```

5. **Mount router.** In `backend/app/main.py`, add
   `app.include_router(join.router)`.

## Tests After

```python
class TestJoinPhoneCheckImplementation:
    async def test_response_shape_includes_required_fields(...)  # tenant_id, tenant_name, member_id, name, has_pin
    async def test_phone_normalization_e164(...)  # "+84 901 234 567" and "0901234567" match same ghost
    async def test_unparseable_phone_returns_empty(...)  # "abc" -> { matches: [] }
```

## Refactor

- After green, run `ruff check app/routers/join.py app/services/join/`.
- Extract `_client_ip` to a small shared util if duplicated 3+ times.

## Success Criteria

- `pytest tests/test_join_qr.py -v` — all tests pass.
- `ruff check app/routers/join.py app/services/join/` — clean.
- Endpoint accessible via curl:
  `curl -X POST 'http://localhost:8000/api/join/check-phone?tenant_id=...&share_token=...' -d '{"phone":"0901234567"}' -H 'Content-Type: application/json'`
  returns `{"matches": [...]}`.

## Risk Assessment

- **Phone enumeration** — mitigated by rate-limit + no 4xx distinction
  between "no match" and "match".
- **Cross-tenant leak** — returned `tenant_name` is public knowledge (group
  names visible to ghost portal users already). Acceptable.

## Security Considerations

- Anonymous endpoint. `share_token` acts as capability URL.
- `normalize_or_none` defends against malformed input.
- No PII beyond name + tenant_name + has_pin flag — mirrors existing
  `preview-link` surface.

## Next Steps

- Phase 02: add PIN-verify (anon, per ghost) + claim (anon → user creation +
  link).