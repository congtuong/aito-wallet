# Phase 02 — Agents Bot `/start <jwt>` Handler

## Context

Backend mints a JWT in Phase 01. Now the bot needs a handler that, when a
user opens `https://t.me/<bot>?start=tg_<jwt>`, consumes the JWT, validates
it against the shared `JWT_SECRET`, ensures the jti hasn't been used, and
upserts the `TelegramLink` row. The existing `/start` (bare command) must
still work — we add a dispatch on `context.args[0]` prefix.

## Files

| Path | Status | Change |
|---|---|---|
| `agents/app/models/telegram_signup.py` | Create | Mirror of `TelegramSignupConsumedJTI` |
| `agents/app/telegram_bot/onboarding.py` | Create | `handle_start_signup(update, ctx)` |
| `agents/app/telegram_bot/bot.py` | Modify | Dispatch `handle_start` to signup when args[0] starts with `tg_` |
| `agents/app/config.py` | Modify | Add `TELEGRAM_BOT_USERNAME` setting |
| `agents/tests/test_start_signup.py` | Create | Handler tests |

## Implementation Details

### Model — `agents/app/models/telegram_signup.py`

Mirror of the backend model — same fields, same indexes. Used by the agents
service to record consumed JTIs.

### Handler — `agents/app/telegram_bot/onboarding.py`

```python
"""Telegram onboarding signup handler — consumes a one-shot JWT and
upserts TelegramLink so the user starts receiving event notifications in
DM.

Triggered by `/start tg_<jwt>` deep-link from the web onboarding flow.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import jwt
from sqlalchemy import select
from telegram import Update
from telegram.ext import ContextTypes

from app.config import settings
from app.database import get_db
from app.models.agents import TelegramLink  # existing model
from app.models.telegram_signup import TelegramSignupConsumedJTI

logger = logging.getLogger(__name__)

JWT_PREFIX = "tg_"


async def handle_start_signup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Verify the JWT, consume it, upsert TelegramLink, reply."""
    if not update.effective_user or not update.effective_chat:
        return
    if not context.args:
        await update.message.reply_text("❌ Missing signup token.")
        return

    raw_token = context.args[0]
    if not raw_token.startswith(JWT_PREFIX):
        # Fall through to plain /start — caller passed nothing useful.
        await update.message.reply_text(
            "👋 Welcome! Use /help to see what I can do."
        )
        return

    raw = raw_token[len(JWT_PREFIX):]
    try:
        payload = jwt.decode(raw, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        await update.message.reply_text("⏰ This signup link expired. Re-do the onboarding step.")
        return
    except jwt.InvalidTokenError as exc:
        logger.warning("Invalid signup JWT: %s", exc)
        await update.message.reply_text("❌ Invalid signup link.")
        return

    try:
        user_id = uuid.UUID(payload["sub"])
        tenant_id = uuid.UUID(payload["tid"])
        jti = payload["jti"]
    except (KeyError, ValueError) as exc:
        logger.warning("Malformed signup JWT payload: %s", exc)
        await update.message.reply_text("❌ Invalid signup link.")
        return

    telegram_user_id = str(update.effective_user.id)
    telegram_chat_id = str(update.effective_chat.id)

    async for db in get_db():
        # 1. Single-use check (race-safe via INSERT ... ON CONFLICT DO NOTHING).
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        stmt = (
            pg_insert(TelegramSignupConsumedJTI)
            .values(
                jti=jti,
                user_id=user_id,
                consumed_at=datetime.now(timezone.utc),
                expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
            )
            .on_conflict_do_nothing(index_elements=["jti"])
            .returning(TelegramSignupConsumedJTI.jti)
        )
        result = await db.execute(stmt)
        if result.scalar_one_or_none() is None:
            await update.message.reply_text(
                "⚠️ This signup link was already consumed. Re-do the onboarding step."
            )
            return

        # 2. Verify user is a member of tenant_id.
        # (Skipped here — frontend only mints for the tenant the user just
        # joined; bot commands rely on active_tenant_id downstream. If user
        # is not a member, TelegramLink.active_tenant_id will still be set;
        # DM commands will return empty until /switch_tenant is used. Safe.)

        # 3. Upsert TelegramLink.
        existing = (await db.execute(
            select(TelegramLink).where(TelegramLink.user_id == user_id)
        )).scalar_one_or_none()

        if existing is not None:
            existing.telegram_user_id = telegram_user_id
            existing.telegram_chat_id = telegram_chat_id
            existing.active_tenant_id = tenant_id
        else:
            db.add(TelegramLink(
                user_id=user_id,
                telegram_user_id=telegram_user_id,
                telegram_chat_id=telegram_chat_id,
                active_tenant_id=tenant_id,
            ))

        await db.commit()
        break

    await update.message.reply_text(
        "✅ Linked! You'll get event pings here in DM.\n"
        "Use /events to see upcoming, /switch to change tenant."
    )
```

### `agents/app/telegram_bot/bot.py` — Dispatch

```python
# In the handler registration block:
from app.telegram_bot.onboarding import handle_start_signup

async def handle_start_dispatch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Route /start <token> to signup handler, bare /start to original."""
    if context.args and context.args[0].startswith("tg_"):
        await handle_start_signup(update, context)
        return
    await handle_start(update, context)  # original bare /start handler

# Replace the existing line:
#     application.add_handler(CommandHandler("start", handle_start))
# with:
    application.add_handler(CommandHandler("start", handle_start_dispatch))
```

### Config — `agents/app/config.py`

```python
TELEGRAM_BOT_USERNAME: str = ""  # e.g. "CourtPayBot" — no @, no https://
```

Set via env in production.

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/agents

# 1. Lint
ruff check app/telegram_bot/onboarding.py app/telegram_bot/bot.py \
            app/models/telegram_signup.py tests/test_start_signup.py

# 2. New tests
uv run pytest tests/test_start_signup.py -v --no-cov -m integration

# 3. Manual smoke (requires running agents service + bot token)
# Mint a token via backend curl (see Phase 01 verification),
# open https://t.me/<bot>?start=tg_<token> in Telegram,
# expect "✅ Linked!" reply.
```

## Edge cases the test file must cover

| Case | Expected |
|---|---|
| Valid JWT, fresh jti | TelegramLink row upserted, "✅ Linked!" reply, jti in DB |
| Same JWT replayed | "⚠️ already consumed" reply, no second upsert |
| Expired JWT | "⏰ expired" reply, no DB writes |
| Malformed JWT | "❌ invalid" reply, no DB writes |
| JWT signed with wrong secret | "❌ invalid" reply, no DB writes |
| User already has TelegramLink for another tenant | Existing row updated (active_tenant_id flipped) |

## Out of scope for this phase

- Frontend polling component (Phase 03)
- Integration tests covering the full chain (Phase 04)
- Daily cleanup arq job for expired jti rows (deferred — at our volume this is negligible)
