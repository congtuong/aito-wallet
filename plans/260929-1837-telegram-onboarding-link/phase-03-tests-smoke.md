# Phase 03 — Tests + Smoke

## Context

Final phase. Backend/bot hookup + frontend component are in earlier
phases. This validates end-to-end behavior plus the security-sensitive
paths (single-use enforcement, replay rejection).

## Files

| Path | Status | Change |
|---|---|---|
| `agents/tests/test_handle_start_signup.py` | Create | Bot handler tests |
| `frontend/components/onboarding/__tests__/LinkTelegramStep.test.tsx` | Create | Component unit tests |

## Bot Handler Tests

```python
"""End-to-end: link-token mint → /start handler → TelegramLink row."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select, update

from app.models.telegram_link import TelegramLink
from app.models.telegram_link_token import TelegramLinkToken
from app.telegram_bot.bot import handle_start

pytestmark = pytest.mark.integration


def _make_update(*, telegram_user_id: int = 999, chat_id: int = 999):
    update = MagicMock()
    update.effective_user = MagicMock(id=telegram_user_id)
    update.effective_chat = MagicMock(id=chat_id)
    update.message = AsyncMock()
    return update


def _make_context(args: list[str]):
    ctx = MagicMock()
    ctx.args = args
    return ctx


@pytest.mark.asyncio
async def test_start_consumes_token_and_upserts_link(db_session):
    user_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    token = "test-token-secret"

    db_session.add(TelegramLinkToken(
        token=token,
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        used_at=None,
    ))
    await db_session.commit()

    update = _make_update()
    ctx = _make_context([token])

    async def _aiter(items):
        for item in items:
            yield item

    with patch("app.telegram_bot.bot.get_db") as mock_get_db:
        mock_get_db.return_value = _aiter([db_session])
        await handle_start(update, ctx)

    # Verify token consumed.
    db_session.expire_all()
    token_row = (await db_session.execute(
        select(TelegramLinkToken).where(TelegramLinkToken.token == token)
    )).scalar_one()
    assert token_row.used_at is not None

    # Verify link upserted.
    link_rows = (await db_session.execute(
        select(TelegramLink).where(TelegramLink.user_id == user_id)
    )).scalars().all()
    assert len(link_rows) == 1
    assert link_rows[0].active_tenant_id == tenant_id
    assert link_rows[0].telegram_user_id == "999"

    # Verify reply.
    reply = update.message.reply_text.call_args.args[0]
    assert "Linked" in reply


@pytest.mark.asyncio
async def test_start_rejects_already_used_token(db_session):
    user_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    token = "used-token"

    db_session.add(TelegramLinkToken(
        token=token,
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        used_at=datetime.now(timezone.utc),  # already consumed
    ))
    await db_session.commit()

    update = _make_update()
    ctx = _make_context([token])

    async def _aiter(items):
        for item in items:
            yield item

    with patch("app.telegram_bot.bot.get_db") as mock_get_db:
        mock_get_db.return_value = _aiter([db_session])
        await handle_start(update, ctx)

    reply = update.message.reply_text.call_args.args[0]
    assert "already" in reply.lower() or "used" in reply.lower() or "invalid" in reply.lower()


@pytest.mark.asyncio
async def test_start_rejects_expired_token(db_session):
    user_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    token = "expired-token"

    db_session.add(TelegramLinkToken(
        token=token,
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),  # expired
        used_at=None,
    ))
    await db_session.commit()

    update = _make_update()
    ctx = _make_context([token])

    async def _aiter(items):
        for item in items:
            yield item

    with patch("app.telegram_bot.bot.get_db") as mock_get_db:
        mock_get_db.return_value = _aiter([db_session])
        await handle_start(update, ctx)

    reply = update.message.reply_text.call_args.args[0]
    assert "expired" in reply.lower() or "invalid" in reply.lower()


@pytest.mark.asyncio
async def test_start_with_no_args_runs_welcome(db_session):
    """Bare /start must still work (regression check)."""
    update = _make_update()
    ctx = _make_context([])

    await handle_start(update, ctx)

    reply = update.message.reply_text.call_args.args[0]
    assert "Welcome" in reply or "welcome" in reply


@pytest.mark.asyncio
async def test_start_rejects_invalid_token(db_session):
    update = _make_update()
    ctx = _make_context(["random-string-not-in-db"])

    async def _aiter(items):
        for item in items:
            yield item

    with patch("app.telegram_bot.bot.get_db") as mock_get_db:
        mock_get_db.return_value = _aiter([db_session])
        await handle_start(update, ctx)

    reply = update.message.reply_text.call_args.args[0]
    assert "invalid" in reply.lower() or "expired" in reply.lower()
```

## Component Unit Tests

```tsx
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { LinkTelegramStep } from "../LinkTelegramStep";

jest.mock("@/lib/api", () => ({
  telegramApi: {
    getStatus: jest.fn(),
    getLinkToken: jest.fn(),
  },
}));
jest.mock("@/lib/context/locale-context", () => ({
  useLocale: () => ({ t: (k: string) => k }),
}));

import { telegramApi } from "@/lib/api";

describe("LinkTelegramStep", () => {
  beforeEach(() => jest.clearAllMocks());

  it("shows already-linked card when getStatus returns is_linked=true", async () => {
    (telegramApi.getStatus as jest.Mock).mockResolvedValue({ is_linked: true });
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={jest.fn()} />);
    await waitFor(() => expect(screen.getByText(/alreadyLinkedTitle/i)).toBeInTheDocument());
  });

  it("shows Yes/Skip buttons when not linked", async () => {
    (telegramApi.getStatus as jest.Mock).mockResolvedValue({ is_linked: false });
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={jest.fn()} />);
    await waitFor(() => expect(screen.getByText(/onboarding.telegram.yes/i)).toBeInTheDocument());
  });

  it("calls onComplete on Skip", async () => {
    (telegramApi.getStatus as jest.Mock).mockResolvedValue({ is_linked: false });
    const onComplete = jest.fn();
    render(<LinkTelegramStep tenantId="tid" onComplete={onComplete} onLinked={jest.fn()} />);
    await waitFor(() => screen.getByText(/onboarding.telegram.skip/i));
    fireEvent.click(screen.getByText(/onboarding.telegram.skip/i));
    expect(onComplete).toHaveBeenCalled();
  });

  it("calls onLinked when polling resolves linked=true", async () => {
    let is_linked = false;
    (telegramApi.getStatus as jest.Mock).mockImplementation(async () => ({ is_linked }));
    (telegramApi.getLinkToken as jest.Mock).mockResolvedValue({
      token: "tg_...",
      bot_username: "bot",
    });
    const onLinked = jest.fn();
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={onLinked} />);
    await waitFor(() => screen.getByText(/onboarding.telegram.yes/i));
    fireEvent.click(screen.getByText(/onboarding.telegram.yes/i));
    setTimeout(() => { is_linked = true; }, 100);
    await waitFor(() => expect(onLinked).toHaveBeenCalled(), { timeout: 5000 });
  });
});
```

## Manual Smoke Checklist

```markdown
## Pre-conditions
- [ ] backend on :8000
- [ ] agents on :8001 with valid bot token + TELEGRAM_BOT_USERNAME env
- [ ] bot @<bot_username> linked to agents service

## Test 1: Mint via existing API
- [ ] curl GET /api/telegram/link-token?tenant_id=X (with bearer)
- [ ] Expect: {token: "abc...", bot_username: "YangLakeDebtBot"}

## Test 2: Bot /start consumes token
- [ ] Open https://t.me/<bot>?start=<token>
- [ ] Tap Start → bot replies "✅ Linked!"
- [ ] Verify in DB: telegram_links row exists, telegram_link_tokens.used_at set

## Test 3: Replay rejected
- [ ] Repeat Test 2 with same token
- [ ] Bot replies "already used or invalid"

## Test 4: Expired token rejected
- [ ] Wait > 1 hour OR manually backdate expires_at
- [ ] Bot replies "invalid or expired"

## Test 5: LinkTelegramStep UI
- [ ] Run wizard → reach LinkTelegramStep
- [ ] Already-linked user sees "✓ Telegram linked" immediately
- [ ] Not-linked user sees Yes / Skip
- [ ] Tap Yes → deep-link opens Telegram
- [ ] After bot confirms → polling resolves → land on /t/{tid}
```

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/agents
ruff check app/telegram_bot/bot.py app/telegram_bot/auth.py \
            app/models/telegram_link_token.py tests/test_handle_start_signup.py
uv run pytest tests/test_handle_start_signup.py -v --no-cov -m integration

cd /media/congtuong/D/personal/badminton_management/frontend
bun test components/onboarding/__tests__/LinkTelegramStep.test.tsx
bun run typecheck
```

## Acceptance

- [ ] All new tests pass
- [ ] Bare `/start` (no args) regression-tested
- [ ] Single-use enforcement confirmed (replay rejected)
- [ ] Expired token rejected
- [ ] Manual smoke green
- [ ] No regressions in existing telegram bot tests
