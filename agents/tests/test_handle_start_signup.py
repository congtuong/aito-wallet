"""TDD red-phase tests for single-use enforcement on Telegram link tokens.

Verifies `verify_link_token` performs an atomic UPDATE-claim so that:
  1. a valid token is consumed exactly once and returns the user/tenant info
  2. a replay (same token, second call) returns None
  3. an expired token returns None
  4. a non-existent token returns None
  5. the row's `used_at` column is set after a successful claim

These tests will fail against the current SELECT-only implementation
because (a) `used_at` doesn't exist on `TelegramLinkToken`, and (b) the
function does not mutate state, so a replay succeeds twice.
"""

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from courtpay_agents.models.telegram_link_token import TelegramLinkToken
from courtpay_agents.telegram_bot.auth import verify_link_token


async def _insert_token(db, *, token: str, user_id, tenant_id, expires_at, used_at=None) -> TelegramLinkToken:
    row = TelegramLinkToken(
        token=token,
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=expires_at,
    )
    db.add(row)
    await db.flush()
    return row


@pytest.mark.asyncio
async def test_verify_link_token_consumes_atomically_and_returns_info(
    db_session, user_id, tenant_id
):
    """First successful call returns user/tenant and stamps used_at."""
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + _one_hour()
    await _insert_token(
        db_session,
        token="VALID_TOKEN_ATOMIC",
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=expires_at,
    )

    info = await verify_link_token(db=db_session, token="VALID_TOKEN_ATOMIC")

    assert info is not None, "valid token must return info on first claim"
    assert info["user_id"] == user_id
    assert info["tenant_id"] == tenant_id

    # Row's used_at must be set to a non-null value
    row = (
        await db_session.execute(
            select(TelegramLinkToken).where(TelegramLinkToken.token == "VALID_TOKEN_ATOMIC")
        )
    ).scalar_one()
    assert row.used_at is not None, "used_at must be stamped after successful claim"


@pytest.mark.asyncio
async def test_verify_link_token_replay_returns_none(
    db_session, user_id, tenant_id
):
    """Second call with same token must return None (single-use)."""
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + _one_hour()
    await _insert_token(
        db_session,
        token="REPLAY_TOKEN",
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=expires_at,
    )

    first = await verify_link_token(db=db_session, token="REPLAY_TOKEN")
    second = await verify_link_token(db=db_session, token="REPLAY_TOKEN")

    assert first is not None, "first call must succeed"
    assert second is None, "replay must return None (single-use)"


@pytest.mark.asyncio
async def test_verify_link_token_expired_returns_none(
    db_session, user_id, tenant_id
):
    """Expired token must return None and must not stamp used_at."""
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - _one_hour()
    await _insert_token(
        db_session,
        token="EXPIRED_TOKEN_ATOMIC",
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=expires_at,
    )

    info = await verify_link_token(db=db_session, token="EXPIRED_TOKEN_ATOMIC")

    assert info is None, "expired token must return None"

    row = (
        await db_session.execute(
            select(TelegramLinkToken).where(TelegramLinkToken.token == "EXPIRED_TOKEN_ATOMIC")
        )
    ).scalar_one()
    assert row.used_at is None, "expired token must NOT have used_at stamped"


@pytest.mark.asyncio
async def test_verify_link_token_unknown_returns_none(db_session):
    """Unknown token must return None without raising."""
    info = await verify_link_token(db=db_session, token="DOES_NOT_EXIST")

    assert info is None


@pytest.mark.asyncio
async def test_verify_link_token_does_not_unlink_existing_telegram_link(
    db_session, user_id, tenant_id
):
    """Claiming a fresh token must not touch unrelated TelegramLink rows.

    Guards against an over-broad UPDATE accidentally affecting sibling tables.
    """
    from courtpay_agents.models.telegram_link import TelegramLink

    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + _one_hour()
    await _insert_token(
        db_session,
        token="ISOLATED_CLAIM",
        user_id=user_id,
        tenant_id=tenant_id,
        expires_at=expires_at,
    )
    pre_link = TelegramLink(
        user_id=user_id,
        telegram_chat_id="999",
        telegram_user_id="999",
    )
    db_session.add(pre_link)
    await db_session.flush()

    info = await verify_link_token(db=db_session, token="ISOLATED_CLAIM")

    assert info is not None
    link = (
        await db_session.execute(
            select(TelegramLink).where(TelegramLink.user_id == user_id)
        )
    ).scalar_one()
    assert link.telegram_chat_id == "999"


def _one_hour():
    from datetime import timedelta

    return timedelta(hours=1)
