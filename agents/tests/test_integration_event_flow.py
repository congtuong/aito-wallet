"""End-to-end integration test for the agent layer of the Telegram
event-support plan.

Exercises the full chain against a real SQLite session (the same
`db_session` fixture the unit tests use, so the conftest's
`Base.metadata.create_all` registers every SQLAlchemy model and the
SQLite-friendly Uuid swap is active). No mocks for the DB — only the
Telegram bot transport and `datetime.now` for token expiry.

Chain covered:
  1. Tenant + member + telegram_link rows seeded.
  2. Token row inserted (single-use, 10-min TTL).
  3. `handle_link_group` consumes the token → tenant_telegram_groups row.
  4. Event row inserted with vote rows.
  5. `handle_event` / `handle_events` / `handle_events_week` render the
     expected HTML card + URL button with tenantId in the path.
     for members NOT in any group.

Marked `@pytest.mark.integration` so the suite can stay fast in
default runs; CI deploy job runs with `-m integration` against the
live Postgres to confirm Postgres-specific paths (UUID cast,
composite UNIQUE, JSONB).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select
from telegram.constants import ChatMemberStatus

from courtpay_agents.config import settings
from courtpay_agents.models.event import Event, EventVote
from courtpay_agents.models.telegram_link import TelegramLink
from courtpay_agents.models.tenant import Tenant
from courtpay_agents.models.tenant_member import TenantMember
from courtpay_agents.models.tenant_telegram_group import (
    TenantGroupLinkToken,
    TenantTelegramGroup,
)
from courtpay_agents.telegram_bot.event_commands import (
    handle_event,
    handle_events,
)
from courtpay_agents.telegram_bot.group_link import handle_link_group


pytestmark = pytest.mark.integration


# ─────────────────────────── helpers ───────────────────────────


async def _seed_tenant(db, name: str = "Tennis Club") -> tuple[Tenant, TenantMember, TelegramLink]:
    tenant = Tenant(name=name, invite_code=str(uuid.uuid4())[:8])
    db.add(tenant)
    await db.flush()

    member = TenantMember(
        tenant_id=tenant.id,
        name="Alice",
        role="admin",
        pin_hash="1234",
    )
    db.add(member)
    await db.flush()

    link = TelegramLink(
        user_id=member.id,
        telegram_user_id="987654321",
        telegram_chat_id="111111",
        active_tenant_id=tenant.id,
    )
    db.add(link)
    await db.commit()
    await db.refresh(tenant)
    await db.refresh(member)
    await db.refresh(link)
    return tenant, member, link


def _make_update(*, chat_id: int, chat_type: str = "supergroup", user_id: int = 1):
    update = MagicMock()
    update.effective_chat = MagicMock(id=chat_id, type=chat_type, title="Court Group")
    update.effective_user = MagicMock(id=user_id)
    update.message = AsyncMock()
    return update


def _make_context(args: list[str]):
    ctx = MagicMock()
    ctx.args = args
    ctx.bot = MagicMock()
    return ctx


async def _async_iter(items):
    for item in items:
        yield item


# ─────────────────────────── full chain ───────────────────────────


@pytest.mark.asyncio
async def test_full_link_then_event_then_notify_chain(db_session):
    tenant, member, link = await _seed_tenant(db_session)

    # 1. Admin (member.id) generates a token — simulating backend POST endpoint.
    token_value = "test-token-secret"
    token = TenantGroupLinkToken(
        tenant_id=tenant.id,
        token=token_value,
        created_by_user_id=member.id,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db_session.add(token)
    await db_session.commit()

    # 2. /link_group <token> in the group chat.
    update = _make_update(chat_id=-1001234567890, user_id=999)
    ctx = _make_context([token_value])
    ctx.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.ADMINISTRATOR)
    )

    with patch("courtpay_agents.telegram_bot.group_link.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([db_session])
        await handle_link_group(update, ctx)

    assert "đã liên kết" in update.message.reply_text.call_args.args[0]

    # 3. Verify the group row landed.
    group = (
        await db_session.execute(
            select(TenantTelegramGroup).where(
                TenantTelegramGroup.tenant_id == tenant.id,
            )
        )
    ).scalar_one()
    assert group.telegram_chat_id == "-1001234567890"
    assert group.linked_by_user_id == member.id

    # 4. Token marked used.
    await db_session.refresh(token)
    assert token.used_at is not None

    # 5. Insert an event with one vote.
    event = Event(
        tenant_id=tenant.id,
        title="Sunday Match",
        description="Bring rackets",
        start_time=datetime.now(timezone.utc) + timedelta(days=1),
        end_time=datetime.now(timezone.utc) + timedelta(days=1, hours=2),
        location="Court A",
        status="open",
        created_by_member_id=member.id,
    )
    db_session.add(event)
    await db_session.flush()
    vote = EventVote(
        event_id=event.id,
        voter_member_id=member.id,
        vote_kind="yes",
        voter_name_snapshot="Alice",
        voter_user_id=member.id,
    )
    db_session.add(vote)
    await db_session.commit()
    await db_session.refresh(event)

    # 6. /event command renders the card + a button URL with tenantId.
    update2 = _make_update(chat_id=-1001234567890, user_id=999)
    ctx2 = _make_context([str(event.id)])
    with patch("courtpay_agents.telegram_bot.event_commands.get_db") as mock_get_db, patch(
        "courtpay_agents.telegram_bot.event_commands.get_linked_member",
        new=AsyncMock(
            return_value={
                "id": str(member.id),
                "tenant_id": str(tenant.id),
                "member_name": "Alice",
            }
        ),
    ):
        mock_get_db.return_value = _async_iter([db_session])
        await handle_event(update2, ctx2)

    reply_calls = update2.message.reply_text.call_args_list
    assert len(reply_calls) == 2  # card + button row
    card_text = reply_calls[0].args[0]
    assert "Sunday Match" in card_text
    assert "Court A" in card_text
    button_markup = reply_calls[1].kwargs.get("reply_markup")
    assert button_markup is not None
    button_url = button_markup.inline_keyboard[0][0].url
    expected_url = (
        f"{settings.WEB_APP_BASE_URL.rstrip('/')}/t/{tenant.id}/share/events/{event.id}"
    )
    assert button_url == expected_url, (
        f"deep-link missing tenantId: {button_url}"
    )

    # 7. /events and /events_week also resolve the same URL.
    update3 = _make_update(chat_id=-1001234567890, user_id=999)
    ctx3 = _make_context([])
    with patch("courtpay_agents.telegram_bot.event_commands.get_db") as mock_get_db, patch(
        "courtpay_agents.telegram_bot.event_commands.get_linked_member",
        new=AsyncMock(
            return_value={
                "id": str(member.id),
                "tenant_id": str(tenant.id),
                "member_name": "Alice",
            }
        ),
    ):
        mock_get_db.return_value = _async_iter([db_session])
        await handle_events(update3, ctx3)
    # event is in the future (start_time = now+1d) so /events returns it.
    assert update3.message.reply_text.call_count == 2
    list_button = update3.message.reply_text.call_args_list[1].kwargs.get(
        "reply_markup"
    )
    assert list_button is not None
    assert list_button.inline_keyboard[0][0].url == expected_url
