---
phase: 2
title: Ghost Login + Security Hardening
status: draft
depends-on: [1]
---

# Phase 2 — Ghost Login + Security Hardening

## Goal

`POST /api/auth/ghost-login` works for any active member (ghost or
real-user). Rate limit + lockout + audit. New `get_member_or_user`
dependency that verifies tenant scope and `auth_version`.

## TDD red

`backend/tests/test_ghost_login.py`:

### Service layer — `TenantService.join(as_ghost=True)`

- Creates row with `user_id=NULL, pin_hash=<bcrypt hash>, auth_version=0`
- Pin must be 6 digits; non-digit / wrong length → ValueError
- Duplicate active ghost `(tenant_id, phone)` → ValueError

### Service layer — `services/auth/ghost_login.py`

- Success returns `AuthResponse` with `access_token`, `refresh_token`,
  `tenant_id`, `member_id`. Real-user path additionally returns
  `user_id`.
- Wrong PIN → `GhostLoginError("invalid_pin")`; attempt counter bumped
- Archived member → `GhostLoginError("archived")`
- No `pin_hash` set on member → `GhostLoginError("pin_required")`
- `pin_disabled_at IS NOT NULL` → `GhostLoginError("locked")`
- 5 attempts / 15 min per `(member_id, ip)` → `GhostLoginError("rate_limited")`
- 10 failed attempts / 24h per `member_id` → sets `pin_disabled_at`,
  returns `GhostLoginError("locked")`
- Audit log row written for success + every failure variant

### Router — `POST /api/auth/ghost-login`

- Body `{ share_token, member_id, pin }`
- 200 with `AuthResponse` on success
- 401 on `invalid_pin`
- 403 on `archived`
- 400 on `pin_required`
- 423 on `locked`
- 429 on `rate_limited`

### Dependency — `get_member_or_user`

- Accepts real-user JWT (has `sub=user_id`, no `tenant_id` claim) →
  resolves user, finds member for path tenant_id
- Accepts ghost JWT (has `sub=member_id`, `tenant_id`, `member_id`,
  `member_auth_version`, `ghost=True`) → resolves member directly
- Rejects ghost JWT whose `tenant_id` claim ≠ path tenant_id → 403
- Rejects JWT whose `member_auth_version` < member current → 401
- Rejects JWT whose `password_version` ≠ user current (when
  `sub=user_id`) → 401
- Real-user JWT with no member row for tenant → 404

### Refresh handler — verify `member_auth_version`

- `POST /api/auth/refresh-token` (existing) verifies
  `member_auth_version` claim in the refresh token payload against the
  current member row's `auth_version` before issuing a new pair. Stale
  refresh tokens are rejected at the refresh step, not just at access-token
  use.
- Implementation: `routers/auth.py` `refresh_token` route calls
  `await _verify_member_auth_version(payload, db)` after `verify_token`
  and before `create_token`. Helper lives in
  `app/services/auth/ghost_login.py` (re-used by `get_member_or_user`).

## TDD green

### `backend/app/services/tenants/service.py`

Add `as_ghost` kwarg to `join()`:

```python
async def join(
    self,
    user_id: uuid.UUID | None = None,
    invite_code: str | None = None,
    pin: str | None = None,
    *,
    share_token: str | None = None,
    tenant_id: uuid.UUID | None = None,
    as_ghost: bool = False,
) -> TenantMember:
    """Existing real-user path. as_ghost=True creates a ghost row
    instead (no User lookup; user_id must be None).
    """
    if as_ghost:
        if not pin or not pin.isdigit() or len(pin) != 6:
            raise ValueError("PIN must be exactly 6 digits")
        if share_token is None or tenant_id is None:
            raise ValueError("share_token and tenant_id required for ghost path")

        # Validate share_token + tenant
        tenant = await self._resolve_share_tenant(share_token, tenant_id)
        # (existing share_token check, refactored to private helper)

        from app.auth.password import hash_password
        member = await self.member_repo.create(
            tenant_id=tenant.id,
            user_id=None,
            name=name,           # new kwarg `name: str`
            phone=phone,         # new kwarg `phone: str | None`
            balance=0,
            role="guest",
            pin_hash=hash_password(pin),
            auth_version=0,
        )
        return member

    # ... existing real-user path unchanged
```

`join(as_ghost=True, name=…, phone=…, pin=…)` — three new kwargs.

### `backend/app/services/members/service.py`

Relax `user_id` guard:

```python
async def add(self, tenant_id, name, phone=None, role="member",
              user_id=None, pin=None) -> TenantMember:
    """Real-user path requires user_id. Ghost path requires pin_hash
    (callers must hash beforehand)."""
    if user_id is None and not pin:
        raise ValueError("user_id or pin required")
    # ... existing duplicate phone check, then create with all kwargs
```

### `backend/app/services/auth/ghost_login.py` (new)

```python
"""Service-layer ghost login: rate limit, lockout, audit, JWT issuance."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta

import bcrypt
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_token
from app.config import settings
from app.models.tenant_member import TenantMember
from app.services.cache.service import RedisCacheService
from app.shared.activity import log_activity
from app.shared.repository import SQLAlchemyRepository
from app.shared.time import now_utc

RATE_LIMIT_ATTEMPTS = 5
RATE_LIMIT_WINDOW = timedelta(minutes=15)
LOCKOUT_ATTEMPTS = 10
LOCKOUT_WINDOW = timedelta(hours=24)


class GhostLoginError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class GhostLoginService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.member_repo = SQLAlchemyRepository(TenantMember, db)
        self.cache = RedisCacheService()

    async def login(
        self,
        *,
        share_token: str,
        member_id: uuid.UUID,
        pin: str,
        ip: str,
        user_agent: str,
    ) -> dict:
        # 1. Load member
        member = await self.member_repo.get_by_id(member_id)
        if member is None or member.archived_at is not None:
            await self._audit(member_id, ip, user_agent, "archived")
            raise GhostLoginError("archived")

        if member.pin_disabled_at is not None:
            await self._audit(member_id, ip, user_agent, "locked")
            raise GhostLoginError("locked")

        if not member.pin_hash:
            await self._audit(member_id, ip, user_agent, "pin_required")
            raise GhostLoginError("pin_required")

        # 2. Rate limit check
        if not await self._rate_limit_ok(member_id, ip):
            await self._audit(member_id, ip, user_agent, "rate_limited")
            raise GhostLoginError("rate_limited")

        # 3. PIN verify (constant-time bcrypt)
        if not bcrypt.checkpw(pin.encode(), member.pin_hash.encode()):
            await self._record_failed_attempt(member_id)
            attempts = await self._failure_count(member_id)
            if attempts >= LOCKOUT_ATTEMPTS:
                member.pin_disabled_at = now_utc()
                await self.db.flush()
                await self._audit(member_id, ip, user_agent, "locked")
                raise GhostLoginError("locked")
            await self._audit(member_id, ip, user_agent, "invalid_pin")
            raise GhostLoginError("invalid_pin")

        # 4. Reset rate limit + failures
        await self._reset_failures(member_id)
        await self._audit(member_id, ip, user_agent, "success")

        # 5. Issue JWT
        payload_extra = {
            "tenant_id": str(member.tenant_id),
            "member_id": str(member.id),
            "member_auth_version": member.auth_version,
            "ghost": True,
        }
        sub = str(member.user_id) if member.user_id else str(member.id)
        access_token = create_token(
            sub,
            minutes=settings.GHOST_JWT_EXPIRE_MINUTES,
            token_type="access",
            extra_payload=payload_extra,
        )
        refresh_token = create_token(
            sub,
            minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
            token_type="refresh",
            extra_payload=payload_extra,
        )

        return {
            "token": access_token,
            "refresh_token": refresh_token,
            "tenant_id": str(member.tenant_id),
            "member_id": str(member.id),
            "user_id": str(member.user_id) if member.user_id else None,
        }

    async def _rate_limit_ok(self, member_id: uuid.UUID, ip: str) -> bool:
        # Redis sliding window with TTL=RATE_LIMIT_WINDOW
        ...

    async def _record_failed_attempt(self, member_id: uuid.UUID) -> None:
        # INCR redis key ghost:fail:{member_id}; TTL=LOCKOUT_WINDOW
        ...

    async def _failure_count(self, member_id: uuid.UUID) -> int:
        ...

    async def _reset_failures(self, member_id: uuid.UUID) -> None:
        ...

    async def _audit(
        self, member_id: uuid.UUID, ip: str, user_agent: str, outcome: str
    ) -> None:
        # log_activity with action="ghost_login", entity_type="member",
        # entity_id=member_id, changes={outcome, ip, user_agent}
        ...
```

### `backend/app/routers/auth.py`

Add route:

```python
@router.post("/ghost-login")
async def ghost_login(
    data: GhostLoginRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthResponse:
    service = GhostLoginService(db)
    ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "unknown")
    try:
        result = await service.login(
            share_token=data.share_token,
            member_id=uuid.UUID(data.member_id),
            pin=data.pin,
            ip=ip,
            user_agent=ua,
        )
    except GhostLoginError as exc:
        status_map = {
            "invalid_pin": 401,
            "archived": 403,
            "pin_required": 400,
            "locked": 423,
            "rate_limited": 429,
        }
        raise HTTPException(status_code=status_map[exc.code], detail=exc.code)
    return AuthResponse(**result)
```

### `backend/app/shared/dependencies.py`

Add `get_member_or_user`:

```python
async def get_member_or_user(
    tenant_id: uuid.UUID,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenantMember:
    """Resolve the caller's TenantMember for *tenant_id* from either a
    real-user JWT or a ghost JWT. Verifies tenant_id claim matches
    path param and member_auth_version matches current row."""
    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise _unauthorized("Invalid token")

    sub = payload.get("sub")
    if not sub:
        raise _unauthorized("Invalid token payload")

    user_repo = SQLAlchemyRepository(User, db)
    member_repo = SQLAlchemyRepository(TenantMember, db)

    sub_uuid = uuid.UUID(sub)
    user = await user_repo.get_by_id(sub_uuid)
    user_id = user.id if user else None

    # Ghost token has sub=member_id; User lookup returns None.
    # Real-user token has sub=user_id; User lookup succeeds.
    if user is not None:
        if _password_version_from_payload(payload) != user.password_version:
            raise _unauthorized("Invalid token")

    token_tenant_id = payload.get("tenant_id")
    if token_tenant_id != str(tenant_id):
        raise HTTPException(403, "Token not valid for this tenant")

    if user_id is not None:
        members = await member_repo.get_all(tenant_id=tenant_id, user_id=user_id)
        if not members:
            raise HTTPException(404, "Not a member of this tenant")
        member = members[0]
    else:
        member = await member_repo.get_by_id(sub_uuid)
        if member is None or member.tenant_id != tenant_id:
            raise HTTPException(404, "Not a member of this tenant")

    if member.auth_version != payload.get("member_auth_version", 0):
        raise _unauthorized("Member session invalidated")
    return member
```

### `backend/app/config.py`

Add `GHOST_JWT_EXPIRE_MINUTES: int = 480`.

## Refactor

- `auth.py` router: extract `GhostLoginRequest` schema to
  `backend/app/schemas/auth.py`.
- `redis_alembic/_TEST` config: ensure test conftest sets
  `GHOST_JWT_EXPIRE_MINUTES` in `_TestSettings`.
- `bcrypt` dependency: confirm already in `pyproject.toml`. If not,
  add.

## Verification

- `cd backend && uv run pytest backend/tests/test_ghost_login.py -v`
  — all green
- `cd backend && uv run pytest --tb=short` — full suite green

## Done when

- Tests green
- Rate limit + lockout verifiable via integration test (5 wrong PINs →
  429, then wait + 10 more → 423)
- Audit log entries appear in `/t/{tid}/activity` for every attempt
- `git diff` shows service + router + dep additions; no other
  regressions
- Commit: `feat(auth): ghost-login endpoint with rate limit + lockout + audit`