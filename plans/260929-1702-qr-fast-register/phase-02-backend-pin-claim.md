# Phase 02 — Backend: PIN Verify + Claim Endpoints

## Context Links

- `backend/app/routers/ghost.py:69-108` — `verify_ghost_pin` (authed ghost).
  We add an **anonymous** variant for the join path.
- `backend/app/services/auth/service.py:54-81` — `register()` creates
  User + calls `MemberService.auto_link_ghost`.
- `backend/app/services/members/service.py:159-174` — `auto_link_ghost` is
  cross-tenant. We will call it after creating the User.
- `backend/app/services/members/service.py:176-184` — `_get_member_for_tenant`
  helper for tenant-scoped member lookup.
- `backend/app/middleware/ghost_rate_limit.py` — add `check_join_pin_verify`
  + `check_join_claim` buckets.
- `backend/app/auth/password.py` — `hash_password`, `verify_password`.

## Overview

- **Priority:** P2
- **Status:** Pending
- **Description:** Two anonymous endpoints:
  1. `POST /api/join/verify-pin` — verify a ghost's PIN before claim
     (anti-impersonation when ghost has one).
  2. `POST /api/join/claim` — create User, link ghost, return AuthResponse.
- TDD-first.

```
POST /api/join/verify-pin
  body: { member_id, pin }
  query: tenant_id, share_token
  → 200 { verified: true } on match
  → 401 on mismatch (or 400 if ghost has no PIN)
  → 404 if member not found / not a ghost / wrong tenant
  → 429 on rate-limit overflow

POST /api/join/claim
  body: { member_id, email, password, name, pin? }
  query: tenant_id, share_token
  → 201 AuthResponse (access + refresh + user info)
  → 409 if member not a ghost anymore (already claimed)
  → 409 if email already exists
  → 401 if pin required but missing/wrong (defense in depth — UI should have verified first)
  → 429 on rate-limit overflow
```

## Key Insights

- PIN verification step is **defense in depth** for the join path. The UI
  flow already calls verify-pin before claim; backend re-checks because the
  claim endpoint is independently callable.
- `auto_link_ghost` (members/service.py:159) sets `user_id` on the matched
  ghost rows + their `name`. We need to call it with the single-target
  ghost id; the existing helper iterates over **all** matches, so we must
  guard: only the chosen ghost for the chosen tenant should be linked.
  Approach: introduce `JoinService.claim_ghost(member_id, user_id, name)`
  that targets one ghost explicitly (tenant-scoped).
- After successful claim, the existing auth path's `login()` is reused to
  mint tokens.
- `share_token` rotation invalidates the QR (already documented).

## Requirements

### Functional

#### `/verify-pin`
1. Validates `share_token` matches tenant.
2. Loads `TenantMember` by `member_id`; must belong to tenant and
   `user_id IS NULL` and `archived_at IS NULL`.
3. If `member.pin is None` → 400 `{"detail": "PIN not set"}` (UI handles).
4. If `member.pin != data.pin` → 401 `{"detail": "Invalid PIN"}`.
5. Returns `{"verified": true}`.
6. Rate-limited: 5/hr per `(tenant_id, member_id)` (reuse
   `check_change_pin` action key pattern).

#### `/claim`
1. Validates `share_token`.
2. Loads ghost member, same guard.
3. If ghost `has_pin` and no `pin` in request → 401.
4. If ghost `has_pin` and `verify_password(pin, ghost.pin)` fails → 401.
5. If email already registered → 409 (mirrors AuthService.register ValueError).
6. Creates User via repository (hash password, normalize phone from ghost).
8. Links ghost: `ghost.user_id = user.id; ghost.name = name; await flush`.
7. Returns AuthResponse (access + refresh).
9. Rate-limited: 5/hr per `(tenant_id, member_id)`.

### Non-Functional
- No DB schema change.
- All async, type-annotated.
- Reuses `AuthService.login()` for token mint.

## Architecture

```
Anonymous request (verify-pin or claim)
   │
   ▼
verify_share_token (existing)
   │
   ▼
rate-limit (existing or new bucket)
   │
   ▼
JoinService.verify_pin(tenant_id, member_id, pin) -> bool
   or
JoinService.claim(tenant_id, member_id, email, password, name, pin?) -> User
   │
   ▼
Response
```

### SOLID

- **SRP:** `JoinService.verify_pin` and `JoinService.claim` are single-purpose.
  `MemberService.auto_link_ghost` stays untouched; we add a targeted
  `claim_one(ghost_id, user_id, name)` variant that the new code calls.
- **OCP:** Add new methods to `JoinService`, do not modify existing flow.
- **LSP:** Returns same `AuthResponse` shape as `/api/auth/register`.

## Related Code Files

### Create

- (already created in Phase 01) `backend/app/services/join/service.py` —
  add `verify_pin` and `claim` methods.
- (already created in Phase 01) `backend/app/routers/join.py` — add two
  endpoints.
- (already created in Phase 01) `backend/tests/test_join_qr.py` — add test
  classes for verify-pin and claim.

### Modify

- `backend/app/middleware/ghost_rate_limit.py` — add
  `check_join_pin_verify(client_ip)` and `check_join_claim(member_id)`.

## Tests Before

Append to `backend/tests/test_join_qr.py`:

```python
class TestJoinVerifyPin:
    async def test_correct_pin_returns_verified(...)
    async def test_wrong_pin_returns_401(...)
    async def test_ghost_without_pin_returns_400(...)
    async def test_already_claimed_returns_404(...)
    async def test_cross_tenant_member_returns_404(...)
    async def test_rate_limit_5_per_member(...)

class TestJoinClaim:
    async def test_successful_claim_returns_auth_tokens(...)
    async def test_claim_with_pin_required_passes(...)
    async def test_claim_with_wrong_pin_returns_401(...)
    async def test_claim_with_existing_email_returns_409(...)
    async def test_claim_already_claimed_member_returns_409(...)
    async def test_after_claim_ghost_user_id_is_set(...)
    async def test_rate_limit_5_per_member(...)
```

## Implementation Steps

1. **Extend rate-limit.** Add to `ghost_rate_limit.py`:
   ```python
   JOIN_PIN_VERIFY_LIMIT = 5
   JOIN_PIN_VERIFY_WINDOW = 3600
   JOIN_CLAIM_LIMIT = 5
   JOIN_CLAIM_WINDOW = 3600

   def check_join_pin_verify(client_ip: str) -> bool:
       return limiter.check("join_pin_verify", client_ip, JOIN_PIN_VERIFY_LIMIT, JOIN_PIN_VERIFY_WINDOW)

   def check_join_claim(member_id: str) -> bool:
       return limiter.check("join_claim", member_id, JOIN_CLAIM_LIMIT, JOIN_CLAIM_WINDOW)
   ```

2. **Extend `JoinService`.** Add `verify_pin` and `claim` methods.

   ```python
   class JoinService:
       async def _load_ghost(self, tenant_id, member_id) -> TenantMember:
           stmt = select(TenantMember).where(
               TenantMember.id == member_id,
               TenantMember.tenant_id == tenant_id,
               TenantMember.user_id.is_(None),
               TenantMember.archived_at.is_(None),
           )
           m = (await self.db.execute(stmt)).scalar_one_or_none()
           if m is None:
               raise ValueError("Ghost not found")
           return m

       async def verify_pin(self, tenant_id, member_id, pin) -> bool:
           member = await self._load_ghost(tenant_id, member_id)
           if not member.has_pin:
               raise ValueError("PIN not set")
           return member.pin == pin  # ghost pins are plaintext per existing code

       async def claim(
           self,
           tenant_id,
           member_id,
           email,
           password,
           name,
           pin: str | None,
       ) -> tuple[User, TenantMember]:
           member = await self._load_ghost(tenant_id, member_id)
           if member.has_pin:
               if not pin or pin != member.pin:
                   raise ValueError("Invalid PIN")

           # Email conflict
           user_repo = SQLAlchemyRepository(User, self.db)
           if await user_repo.get_all(email=email):
               raise ValueError("Email already registered")

           user = await user_repo.create(
               email=email,
               password_hash=hash_password(password),
               name=name,
               phone=member.phone,
               webhook_secret=secrets.token_urlsafe(24),
           )

           member.user_id = user.id
           member.name = name
           await self.db.flush()
           return user, member
   ```

3. **Add router endpoints.** Append to `backend/app/routers/join.py`:

   ```python
   class JoinVerifyPinRequest(BaseModel):
       member_id: uuid.UUID
       pin: str

   class JoinVerifyPinResponse(BaseModel):
       verified: bool

   @router.post("/verify-pin", response_model=JoinVerifyPinResponse)
   async def verify_join_pin(
       data: JoinVerifyPinRequest,
       request: Request,
       tenant_id: uuid.UUID,
       share_token: uuid.UUID,
       _tenant: Annotated[Tenant, Depends(verify_share_token)],
       db: Annotated[AsyncSession, Depends(get_db)],
   ):
       if not check_join_pin_verify(_client_ip(request)):
           raise HTTPException(429, "Too many verify attempts.")
       try:
           ok = await JoinService(db).verify_pin(tenant_id, data.member_id, data.pin)
       except ValueError as e:
           msg = str(e)
           if msg == "PIN not set":
               raise HTTPException(400, detail=msg)
           raise HTTPException(404, detail=msg)
       if not ok:
           raise HTTPException(401, detail="Invalid PIN")
       return JoinVerifyPinResponse(verified=True)


   class JoinClaimRequest(BaseModel):
       member_id: uuid.UUID
       email: EmailStr
       password: str
       name: str
       pin: str | None = None

   @router.post("/claim", response_model=AuthResponse, status_code=201)
   async def claim_join(
       data: JoinClaimRequest,
       request: Request,
       tenant_id: uuid.UUID,
       share_token: uuid.UUID,
       _tenant: Annotated[Tenant, Depends(verify_share_token)],
       db: Annotated[AsyncSession, Depends(get_db)],
   ):
       if not check_join_claim(str(data.member_id)):
           raise HTTPException(429, "Too many claim attempts.")
       service = JoinService(db)
       try:
           user, _ = await service.claim(
               tenant_id=tenant_id,
               member_id=data.member_id,
               email=data.email,
               password=data.password,
               name=data.name,
               pin=data.pin,
           )
       except ValueError as e:
           msg = str(e)
           if "already registered" in msg:
               raise HTTPException(409, detail=msg)
           if "PIN" in msg:
               raise HTTPException(401, detail=msg)
           raise HTTPException(400, detail=msg)

       tokens = await AuthService(
           SQLAlchemyRepository(User, db), db
       ).login(data.email, data.password)
       return AuthResponse(
           access_token=tokens["access_token"],
           refresh_token=tokens["refresh_token"],
           token=tokens["access_token"],
           user_id=user.id,
           name=user.name,
           email=user.email,
       )
   ```

4. **Import updates** in `routers/join.py`:
   - `from app.auth.password import hash_password` (unused now; remove).
   - `from app.services.auth.service import AuthService`.
   - `from app.schemas.auth import AuthResponse`.
   - `from pydantic import EmailStr`.

## Tests After

Run full file:
```bash
cd backend && pytest tests/test_join_qr.py -v
```

## Refactor

- After green, consider extracting `_load_ghost` to a public helper on
  `TenantMember` repository if used elsewhere (Phase 03 may need it).
- Confirm `hash_password` import removed from router (claim uses
  `JoinService.claim` which has it).

## Success Criteria

- All 13 new tests pass.
- Manual sanity: simulate full flow via test client (Phase 04 integration).

## Risk Assessment

- **Race:** two clients claim same ghost → second loses. Mitigated by
  `user_id IS NULL` guard; second `_load_ghost` raises "Ghost not found".
- **Plaintext PIN check** — matches existing `ghost.py:96` pattern. Not
  changing security model here (out of scope).

## Security Considerations

- Anon endpoint. `share_token` gates access. Rate-limit per IP for verify,
  per member for claim.
- No tenant_id leak: `verify_share_token` requires valid token for the
  claimed tenant.
- Email + password validation done by Pydantic (`EmailStr`, length checks
  mirror AuthService.register).

## Next Steps

- Phase 03: frontend multi-step wizard on `/join/qr`.