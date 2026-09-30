# Phase 01 — Backend JWT Mint + Consumed JTI

## Context

The frontend onboarding wizard needs a way to hand a single-use, short-lived
JWT to the user that, when tapped as a Telegram deep-link, lets the bot
upsert `TelegramLink` without further UI prompts. Backend issues the JWT;
agents bot consumes it. Both services already share `JWT_SECRET`
(`backend/app/config.py:6`, `agents/app/config.py:65`), so verification is
just an HMAC check.

This phase delivers three things:

1. `POST /api/onboarding/telegram-signup-token` — mints the JWT, returns the
   bot deep-link.
2. `GET /api/me/telegram-link?tenant_id=` — frontend polls this after the
   deep-link opens, gets `{linked: bool, telegram_user_id?}`.
3. `telegram_signup_consumed_jti` table + Alembic migration — single-use
   enforcement with self-cleaning TTL.

## Files

| Path | Status | Change |
|---|---|---|
| `backend/app/models/telegram_signup.py` | Create | `TelegramSignupConsumedJTI` model + `__init__.py` export |
| `backend/alembic/versions/<ts>_add_telegram_signup_consumed_jti.py` | Create | Alembic migration |
| `backend/app/api/onboarding.py` (or new file `backend/app/api/telegram_signup.py`) | Create | `POST /api/onboarding/telegram-signup-token` endpoint |
| `backend/app/api/me.py` (or wherever `GET /me` lives) | Modify | Add `GET /me/telegram-link?tenant_id=` |
| `backend/tests/test_telegram_signup_token.py` | Create | Endpoint + edge tests |

## Implementation Details

### Model — `backend/app/models/telegram_signup.py`

```python
"""Single-use JWT tracking for Telegram onboarding signup links."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TelegramSignupConsumedJTI(Base):
    """Tracks single-use JWT JTIs consumed by the agents bot.

    Insertion = consume. Existence = already used → reject replay.
    `expires_at` mirrors JWT exp; daily arq cleanup deletes expired rows.
    """

    __tablename__ = "telegram_signup_consumed_jti"

    jti: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    consumed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
```

Mirror in `agents/app/models/telegram_signup.py` for the agents service (read + insert).

### Alembic migration

```python
# revisions/<ts>_add_telegram_signup_consumed_jti.py
def upgrade() -> None:
    op.create_table(
        "telegram_signup_consumed_jti",
        sa.Column("jti", sa.String(36), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_telegram_signup_consumed_jti_expires_at",
        "telegram_signup_consumed_jti",
        ["expires_at"],
    )

def downgrade() -> None:
    op.drop_index("ix_telegram_signup_consumed_jti_expires_at")
    op.drop_table("telegram_signup_consumed_jti")
```

### Endpoint — `POST /api/onboarding/telegram-signup-token`

```python
# backend/app/api/telegram_signup.py
import jwt
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.database import get_session
from app.deps.auth import get_current_user  # whatever the existing user dep is
from app.models.telegram_signup import TelegramSignupConsumedJTI

router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])

JWT_PREFIX = "tg_"
JWT_TTL = timedelta(minutes=5)


class MintRequest(BaseModel):
    tenant_id: uuid.UUID


class MintResponse(BaseModel):
    token: str          # the full JWT, prefixed tg_
    deep_link: str      # https://t.me/<bot_username>?start=<token>
    bot_username: str
    expires_at: datetime


@router.post("/telegram-signup-token", response_model=MintResponse, status_code=201)
async def mint_telegram_signup_token(
    body: MintRequest,
    current_user = Depends(get_current_user),
    session = Depends(get_session),
) -> MintResponse:
    """Issue a single-use JWT for Telegram onboarding link.

    Pre-conditions:
    - caller is authenticated (any role; not admin-only)
    - caller is or becomes a member of body.tenant_id (handled by bot-side
      verification in phase 02; this endpoint just mints the token)
    """
    jti = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + JWT_TTL
    payload = {
        "sub": str(current_user.id),
        "tid": str(body.tenant_id),
        "jti": jti,
        "exp": expires_at,
        "iat": datetime.now(timezone.utc),
    }
    raw = jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")
    token = f"{JWT_PREFIX}{raw}"

    bot_username = settings.TELEGRAM_BOT_USERNAME  # add to config if missing
    deep_link = f"https://t.me/{bot_username}?start={token}"

    return MintResponse(
        token=token,
        deep_link=deep_link,
        bot_username=bot_username,
        expires_at=expires_at,
    )
```

### Endpoint — `GET /me/telegram-link`

```python
@router.get("/me/telegram-link")
async def get_my_telegram_link(
    tenant_id: uuid.UUID,
    current_user = Depends(get_current_user),
    session = Depends(get_session),
) -> dict:
    """Polled by frontend after deep-link opens. Returns link status."""
    from sqlalchemy import select
    from app.models.agents import TelegramLink

    row = (await session.execute(
        select(TelegramLink).where(
            TelegramLink.user_id == current_user.id,
            TelegramLink.active_tenant_id == tenant_id,
        )
    )).scalar_one_or_none()

    return {
        "linked": row is not None,
        "telegram_user_id": row.telegram_user_id if row else None,
    }
```

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/backend

# 1. Lint
ruff check app/api/telegram_signup.py app/models/telegram_signup.py \
            tests/test_telegram_signup_token.py

# 2. New tests
uv run pytest tests/test_telegram_signup_token.py -v --no-cov -m integration

# 3. Migration applies on the test DB
uv run alembic upgrade head

# 4. Manual smoke (requires running backend)
curl -fsS -X POST http://localhost:8000/api/onboarding/telegram-signup-token \
  -H "Authorization: Bearer <jwt>" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"<uuid>"}' | jq .
# Expect: { token: "tg_...", deep_link: "https://t.me/...", ... }
```

## Edge cases the test file must cover

| Case | Expected |
|---|---|
| Authenticated caller, valid tenant | 201, token starts with `tg_`, JWT decodable, `exp` within 5min |
| Missing JWT (anonymous) | 401 |
| Invalid `tenant_id` UUID | 422 |
| Tenant doesn't exist | Allow mint (bot-side rejects in phase 02); don't leak existence here |
| Re-mint multiple tokens for same user | 201 each time, different `jti`s (independent nonces) |

## Out of scope for this phase

- Bot-side JWT verification (Phase 02)
- Frontend integration (Phase 03)
- Daily arq cleanup job for expired `telegram_signup_consumed_jti` rows (Phase 04 follow-up; deferred — they don't bloat at our volume)
