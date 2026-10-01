# Phase 01 — Add `used_at` + Extend `handle_start`

## Context

`TelegramLinkToken` already exists. We need single-use enforcement (via
`used_at`, mirroring `PasswordResetToken`) and a bot-side `/start <token>`
handler that consumes the token.

## Files

| Path | Status | Change |
|---|---|---|
| `agents/app/models/telegram_link_token.py` | Modify | Add `used_at` column |
| `backend/app/models/agents.py` | Modify | Add `used_at` column to mirror |
| `agents/alembic/versions/<ts>_add_used_at_to_telegram_link_tokens.py` | Create | Agents migration |
| `backend/alembic/versions/<ts>_add_used_at_to_telegram_link_tokens.py` | Create | Backend migration |
| `agents/app/telegram_bot/auth.py` | Modify | `verify_link_token` → atomic claim-via-UPDATE, sets `used_at` |
| `agents/app/telegram_bot/bot.py` | Modify | Extend `handle_start` to dispatch on args |
| `agents/tests/test_handle_start_signup.py` | Create | Bot handler tests |

## Implementation

### Model change — `agents/app/models/telegram_link_token.py`

```python
class TelegramLinkToken(Base, BaseMixin):
    """Temporary token for linking a user to their Telegram account."""

    __tablename__ = "telegram_link_tokens"

    token: Mapped[str] = mapped_column(String, index=True, unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    @property
    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self.expires_at.replace(tzinfo=timezone.utc)
```

Same change in `backend/app/models/agents.py:62` (TelegramLinkToken mirror).

### Alembic migration (both agents + backend)

```python
def upgrade() -> None:
    op.add_column(
        "telegram_link_tokens",
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
    )

def downgrade() -> None:
    op.drop_column("telegram_link_tokens", "used_at")
```

### `verify_link_token` — atomic claim (mirrors PasswordResetToken)

```python
# agents/app/telegram_bot/auth.py
async def verify_link_token(
    db: AsyncSession,
    token: str,
) -> dict[str, Any] | None:
    """Atomically consume a link token. Returns user info or None.

    Single-use: sets used_at on first claim. Subsequent calls return None.
    """
    from app.models.telegram_link_token import TelegramLinkToken

    now = datetime.now(timezone.utc)

    # Atomic claim: only succeeds if used_at IS NULL and not expired.
    claim = await db.execute(
        update(TelegramLinkToken)
        .where(
            TelegramLinkToken.token == token,
            TelegramLinkToken.used_at.is_(None),
            TelegramLinkToken.expires_at > now.replace(tzinfo=None),
        )
        .values(used_at=now.replace(tzinfo=None))
        .returning(TelegramLinkToken.user_id, TelegramLinkToken.tenant_id)
    )
    row = claim.first()
    await db.commit()
    if row is None:
        return None
    return {"user_id": row.user_id, "tenant_id": row.tenant_id}
```

### Extend `handle_start` — `agents/app/telegram_bot/bot.py`

```python
async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Bare /start → welcome. /start <token> → consume link token."""
    if context.args:
        token = context.args[0]
        await _consume_link_token(update, context, token)
        return

    # Existing bare /start welcome logic — unchanged.
    await update.message.reply_text(
        "👋 Welcome! Use /help to see what I can do."
    )


async def _consume_link_token(update, context, token: str) -> None:
    """Validate token, link the user's Telegram, reply."""
    async for db in get_db():
        info = await verify_link_token(db, token)
        if info is None:
            await update.message.reply_text(
                "⚠️ Invalid, expired, or already-used link token."
            )
            return

        try:
            await link_telegram_account(
                db,
                user_id=info["user_id"],
                telegram_user_id=str(update.effective_user.id),
                telegram_chat_id=str(update.effective_chat.id),
            )
            # Set active_tenant_id for /switch compatibility
            await _set_active_tenant(db, info["user_id"], info["tenant_id"])
        except ValueError as exc:
            await update.message.reply_text(f"❌ {exc}")
            return
        break

    await update.message.reply_text(
        "✅ Linked! You'll get event pings here in DM.\n"
        "Use /events to see upcoming, /switch to change tenant."
    )


async def _set_active_tenant(db, user_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    from app.models.telegram_link import TelegramLink
    from sqlalchemy import select
    result = await db.execute(
        select(TelegramLink).where(TelegramLink.user_id == user_id)
    )
    row = result.scalar_one_or_none()
    if row is not None:
        row.active_tenant_id = tenant_id
        await db.commit()
```

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/agents

# 1. Migration applies
uv run alembic upgrade head

# 2. New tests
uv run pytest tests/test_handle_start_signup.py -v --no-cov -m integration

# 3. Manual smoke:
#    a) /api/telegram/link-token?tenant_id=X (auth'd) → returns token
#    b) Open https://t.me/<bot>?start=<token> in Telegram
#    c) Bot replies "✅ Linked!"
#    d) /events returns events for the tenant
```

## Edge cases the test file must cover

| Case | Expected |
|---|---|
| `/start <valid-token>` | "✅ Linked!" reply, `TelegramLinkToken.used_at` set, `TelegramLink` upserted |
| `/start <same-token>` (replay) | "⚠️ already used" reply, no second upsert |
| `/start <expired-token>` | "⚠️ expired" reply |
| `/start <invalid-token>` (random string) | "⚠️ invalid" reply |
| `/start` (no args) | Bare welcome, unchanged |
| `/start <token>` for already-linked telegram | Existing `link_telegram_account` raises ValueError; bot replies "already linked to another account" |

## Out of scope

- Frontend `LinkTelegramStep` (Phase 02)
- Wizard consolidation (linked plan)
- Frontend tests (Phase 03)
