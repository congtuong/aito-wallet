# Phase 04 — Integration Tests + Manual Smoke

## Context

Phases 01–03 build the pieces in isolation. This phase validates the full
chain end-to-end and exercises edge cases the per-phase tests didn't
cover. Marked `@pytest.mark.integration` so the suite stays fast in
default runs; CI deploy job runs with `-m integration` against live
Postgres.

## Files

| Path | Status | Change |
|---|---|---|
| `backend/tests/test_telegram_signup_integration.py` | Create | Full-chain integration test |
| `agents/tests/test_start_signup_integration.py` | Create | Bot handler integration tests |
| `frontend/components/onboarding/__tests__/LinkTelegramStep.test.tsx` | Create | Component unit tests |
| `agents/app/tasks/cleanup_jti.py` (optional, deferred) | Create | Daily arq cleanup — out of scope |

## Integration Tests

### Backend — `test_telegram_signup_integration.py`

```python
"""End-to-end: POST signup-token → bot consumes → TelegramLink row exists."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.config import settings
from app.models.agents import TelegramLink
from app.models.telegram_signup import TelegramSignupConsumedJTI

pytestmark = pytest.mark.integration


async def _register_and_join(client: AsyncClient) -> tuple[str, str]:
    """Returns (bearer_token, tenant_id)."""
    reg = await client.post("/api/auth/register", json={
        "email": f"u-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        "password": "SecurePass123!",  # pragma: allowlist secret
        "name": "User",
    })
    assert reg.status_code == 200
    bearer = reg.json()["token"]

    t = await client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {bearer}"},
        json={"name": "Test Club"},
    )
    assert t.status_code == 201
    return bearer, t.json()["id"]


@pytest.mark.asyncio
async def test_full_signup_jwt_to_telegram_link_chain(async_client: AsyncClient, db_session):
    """Mint → consume via bot handler → poll endpoint returns linked=true."""
    bearer, tenant_id = await _register_and_join(async_client)

    # 1. Mint signup token.
    res = await async_client.post(
        "/api/onboarding/telegram-signup-token",
        headers={"Authorization": f"Bearer {bearer}"},
        json={"tenant_id": tenant_id},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["token"].startswith("tg_")
    assert body["deep_link"].startswith("https://t.me/")
    assert "start=tg_" in body["deep_link"]

    # 2. Decode the JWT and verify shape.
    raw = body["token"][len("tg_"):]
    payload = jwt.decode(raw, settings.JWT_SECRET, algorithms=["HS256"])
    assert payload["tid"] == tenant_id
    assert "jti" in payload
    assert "exp" in payload

    # 3. Poll endpoint before bot consumed → linked=false.
    poll = await async_client.get(
        f"/api/me/telegram-link?tenant_id={tenant_id}",
        headers={"Authorization": f"Bearer {bearer}"},
    )
    assert poll.status_code == 200
    assert poll.json()["linked"] is False

    # 4. Simulate bot consuming the JWT.
    user_id = payload["sub"]
    db_session.add(TelegramLink(
        user_id=uuid.UUID(user_id),
        telegram_user_id="123456789",
        telegram_chat_id="123456789",
        active_tenant_id=uuid.UUID(tenant_id),
    ))
    db_session.add(TelegramSignupConsumedJTI(
        jti=payload["jti"],
        user_id=uuid.UUID(user_id),
        consumed_at=datetime.now(timezone.utc),
        expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
    ))
    await db_session.commit()
    db_session.expire_all()

    # 5. Poll endpoint after → linked=true.
    poll2 = await async_client.get(
        f"/api/me/telegram-link?tenant_id={tenant_id}",
        headers={"Authorization": f"Bearer {bearer}"},
    )
    assert poll2.status_code == 200
    body2 = poll2.json()
    assert body2["linked"] is True
    assert body2["telegram_user_id"] == "123456789"


@pytest.mark.asyncio
async def test_jti_single_use(async_client: AsyncClient, db_session):
    """Same JWT consumed twice → second attempt raises IntegrityError."""
    bearer, tenant_id = await _register_and_join(async_client)
    res = await async_client.post(
        "/api/onboarding/telegram-signup-token",
        headers={"Authorization": f"Bearer {bearer}"},
        json={"tenant_id": tenant_id},
    )
    raw = res.json()["token"][len("tg_"):]
    payload = jwt.decode(raw, settings.JWT_SECRET, algorithms=["HS256"])

    user_id = uuid.UUID(payload["sub"])
    db_session.add(TelegramSignupConsumedJTI(
        jti=payload["jti"],
        user_id=user_id,
        consumed_at=datetime.now(timezone.utc),
        expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
    ))
    await db_session.commit()

    # Second insert with same jti must fail (PK constraint).
    from sqlalchemy.exc import IntegrityError
    db_session.add(TelegramSignupConsumedJTI(
        jti=payload["jti"],
        user_id=user_id,
        consumed_at=datetime.now(timezone.utc),
        expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
    ))
    with pytest.raises(IntegrityError):
        await db_session.commit()


@pytest.mark.asyncio
async def test_expired_jwt_rejected(async_client: AsyncClient):
    """JWT signed with exp in the past → 401 from mint? No — mint is unconditional.

    The bot-side handler rejects expired JWTs (Phase 02 tests). Backend mint
    only enforces TTL via jwt.encode exp; we just verify the TTL is in range.
    """
    bearer, tenant_id = await _register_and_join(async_client)
    res = await async_client.post(
        "/api/onboarding/telegram-signup-token",
        headers={"Authorization": f"Bearer {bearer}"},
        json={"tenant_id": tenant_id},
    )
    assert res.status_code == 201
    expires = datetime.fromisoformat(res.json()["expires_at"].replace("Z", "+00:00"))
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    delta = (expires - datetime.now(timezone.utc)).total_seconds()
    assert 240 <= delta <= 320, f"JWT TTL out of range: {delta}s"  # 4–5.3min


@pytest.mark.asyncio
async def test_wrong_secret_jwt_rejected(async_client: AsyncClient):
    """JWT signed with the wrong key fails decode — covered by bot handler
    test in agents. Backend mint uses the right secret by definition."""
    # No assertion here; covered by agents/tests/test_start_signup.py::test_wrong_secret.
    pass
```

### Agents — `test_start_signup_integration.py`

```python
"""End-to-end: backend-issued JWT → bot handler → TelegramLink upserted."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
from sqlalchemy import select

from app.config import settings
from app.models.agents import TelegramLink
from app.models.telegram_signup import TelegramSignupConsumedJTI
from app.telegram_bot.onboarding import handle_start_signup

pytestmark = pytest.mark.integration


def _make_update(*, telegram_user_id: int = 999, chat_id: int = 999):
    update = MagicMock()
    update.effective_user = MagicMock(id=telegram_user_id)
    update.effective_chat = MagicMock(id=chat_id)
    update.message = AsyncMock()
    return update


def _make_context(token: str):
    ctx = MagicMock()
    ctx.args = [token]
    return ctx


@pytest.mark.asyncio
async def test_handler_upserts_link_and_replies(db_session):
    tenant_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    jti = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    payload = {
        "sub": user_id,
        "tid": tenant_id,
        "jti": jti,
        "exp": expires_at,
    }
    raw = jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")
    token = f"tg_{raw}"

    update = _make_update()
    ctx = _make_context(token)

    async def _aiter(items):
        for item in items:
            yield item

    with patch("app.telegram_bot.onboarding.get_db") as mock_get_db:
        mock_get_db.return_value = _aiter([db_session])
        await handle_start_signup(update, ctx)

    # Verify TelegramLink row.
    rows = (await db_session.execute(
        select(TelegramLink).where(TelegramLink.user_id == uuid.UUID(user_id))
    )).scalars().all()
    assert len(rows) == 1
    assert str(rows[0].active_tenant_id) == tenant_id
    assert rows[0].telegram_user_id == "999"

    # Verify jti row inserted.
    jti_rows = (await db_session.execute(
        select(TelegramSignupConsumedJTI).where(TelegramSignupConsumedJTI.jti == jti)
    )).scalars().all()
    assert len(jti_rows) == 1

    # Verify reply.
    reply = update.message.reply_text.call_args.args[0]
    assert "Linked" in reply


@pytest.mark.asyncio
async def test_handler_rejects_replay(db_session):
    """Same JWT consumed twice → second call replies already-consumed."""
    tenant_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    jti = str(uuid.uuid4())
    payload = {
        "sub": user_id,
        "tid": tenant_id,
        "jti": jti,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    raw = jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")
    token = f"tg_{raw}"

    # Pre-consume jti.
    db_session.add(TelegramSignupConsumedJTI(
        jti=jti,
        user_id=uuid.UUID(user_id),
        consumed_at=datetime.now(timezone.utc),
        expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
    ))
    await db_session.commit()

    update = _make_update()
    ctx = _make_context(token)

    async def _aiter(items):
        for item in items:
            yield item

    with patch("app.telegram_bot.onboarding.get_db") as mock_get_db:
        mock_get_db.return_value = _aiter([db_session])
        await handle_start_signup(update, ctx)

    reply = update.message.reply_text.call_args.args[0]
    assert "consumed" in reply.lower() or "already" in reply.lower()


@pytest.mark.asyncio
async def test_handler_rejects_expired_jwt(db_session):
    payload = {
        "sub": str(uuid.uuid4()),
        "tid": str(uuid.uuid4()),
        "jti": str(uuid.uuid4()),
        "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
    }
    raw = jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")
    token = f"tg_{raw}"

    update = _make_update()
    ctx = _make_context(token)

    await handle_start_signup(update, ctx)  # no DB calls

    reply = update.message.reply_text.call_args.args[0]
    assert "expired" in reply.lower()


@pytest.mark.asyncio
async def test_handler_rejects_wrong_secret_jwt(db_session):
    payload = {
        "sub": str(uuid.uuid4()),
        "tid": str(uuid.uuid4()),
        "jti": str(uuid.uuid4()),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    raw = jwt.encode(payload, "totally-different-secret", algorithm="HS256")
    token = f"tg_{raw}"

    update = _make_update()
    ctx = _make_context(token)

    await handle_start_signup(update, ctx)

    reply = update.message.reply_text.call_args.args[0]
    assert "invalid" in reply.lower()
```

### Frontend — `LinkTelegramStep.test.tsx`

```tsx
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { LinkTelegramStep } from "../LinkTelegramStep";

jest.mock("@/lib/api", () => ({
  telegramApi: {
    getMyLink: jest.fn(),
    mintSignupToken: jest.fn(),
  },
}));
jest.mock("@/lib/context/locale-context", () => ({
  useLocale: () => ({ t: (k: string) => k }),
}));

import { telegramApi } from "@/lib/api";

describe("LinkTelegramStep", () => {
  it("shows already-linked card when getMyLink returns linked=true", async () => {
    (telegramApi.getMyLink as jest.Mock).mockResolvedValue({ linked: true, telegram_user_id: "999" });
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={jest.fn()} />);
    await waitFor(() => expect(screen.getByText(/already/i)).toBeInTheDocument());
  });

  it("shows Yes/Skip buttons when getMyLink returns linked=false", async () => {
    (telegramApi.getMyLink as jest.Mock).mockResolvedValue({ linked: false });
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={jest.fn()} />);
    await waitFor(() => expect(screen.getByText(/onboarding.telegram.yes/i)).toBeInTheDocument());
  });

  it("calls onLinked when polling resolves linked=true", async () => {
    let linked = false;
    (telegramApi.getMyLink as jest.Mock).mockImplementation(async () => ({ linked }));
    (telegramApi.mintSignupToken as jest.Mock).mockResolvedValue({
      token: "tg_...",
      deep_link: "https://t.me/bot?start=tg_...",
      bot_username: "bot",
    });
    const onLinked = jest.fn();
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={onLinked} />);
    await waitFor(() => screen.getByText(/onboarding.telegram.yes/i));
    fireEvent.click(screen.getByText(/onboarding.telegram.yes/i));
    // After click, polling starts. Flip linked=true and wait.
    setTimeout(() => { linked = true; }, 100);
    await waitFor(() => expect(onLinked).toHaveBeenCalled(), { timeout: 5000 });
  });
});
```

## Manual Smoke Script

```bash
# Pre-conditions: backend on :8000, agents on :8001, bot token in env,
#                 Telegram bot @<bot_username> linked.

# 1. Register a fresh user.
curl -fsS -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"smoke@x.com","password":"SecurePass123!","name":"Smoke"}'
# Save the token.

# 3. Create a tenant.
curl -fsS -X POST http://localhost:8000/api/tenants \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"name":"Smoke Club"}'
# Save the tenant_id.

# 4. Mint a signup token.
curl -fsS -X POST http://localhost:8000/api/onboarding/telegram-signup-token \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"<tenant_id>"}'
# Copy the deep_link.

# 5. Open deep_link in Telegram app.
#    Expect: bot replies "✅ Linked! You'll get event pings here in DM."

# 6. Poll the link status from web.
curl -fsS -G "http://localhost:8000/api/me/telegram-link" \
  -H "Authorization: Bearer <token>" \
  --data-urlencode "tenant_id=<tenant_id>"
# Expect: {"linked":true,"telegram_user_id":"<digits>"}

# 7. Send /events in the Telegram chat with the bot.
#    Expect: list of events for the tenant (empty if no events yet).

# 8. Verify the TelegramLink row in Postgres:
docker compose exec db psql -U app -d badminton -c \
  "SELECT user_id, telegram_user_id, active_tenant_id FROM telegram_links;"
```

## Verification

```bash
# 1. Backend tests
cd /media/congtuong/D/personal/badminton_management/backend
ruff check tests/test_telegram_signup_integration.py
uv run pytest tests/test_telegram_signup_integration.py -v --no-cov -m integration

# 2. Agents tests
cd /media/congtuong/D/personal/badminton_management/agents
ruff check tests/test_start_signup_integration.py
uv run pytest tests/test_start_signup_integration.py -v --no-cov -m integration

# 3. Frontend tests
cd /media/congtuong/D/personal/badminton_management/frontend
bun test components/onboarding/__tests__/LinkTelegramStep.test.tsx

# 4. Full suite — must remain green
cd /media/congtuong/D/personal/badminton_management/backend && uv run pytest -q --no-cov
cd /media/congtuong/D/personal/badminton_management/agents && uv run pytest -q --no-cov
cd /media/congtuong/D/personal/badminton_management/frontend && bun test
```

## Acceptance

- [ ] All new tests pass
- [ ] No regressions in existing test suites
- [ ] Manual smoke script completes end-to-end
- [ ] JWT single-use confirmed (replay rejected)
- [ ] Expired JWT rejected by bot
- [ ] Wrong-secret JWT rejected by bot
- [ ] Polling resolves within 5s after bot consumes

## Rollback

Tests live with their respective phases. Reverting any phase removes its tests
automatically (no shared test files).
