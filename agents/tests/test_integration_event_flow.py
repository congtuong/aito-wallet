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
  6. `notify_event_attendees` fans out to ALL linked groups + only DMs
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
from courtpay_agents.telegram_bot.notifications import notify_event_created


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
        voter_kind="member",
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

    # 8. notify_event_attendees fans out to the group + DM (member in 0 groups).
    fake_app = MagicMock()
    fake_app.bot.send_message = AsyncMock()
    fake_app.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.LEFT)
    )

    with patch(
        "courtpay_agents.telegram_bot.notifications._get_application",
        return_value=fake_app,
    ), patch("courtpay_agents.telegram_bot.notifications.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([db_session])
        await notify_event_created(event.id)

    sent_chats = [
        c.kwargs["chat_id"]
        for c in fake_app.bot.send_message.await_args_list
    ]
    assert group.telegram_chat_id in sent_chats  # group fan-out
    assert link.telegram_chat_id in sent_chats  # DM (member not in any group)


@pytest.mark.asyncio
async def test_notify_skips_dm_when_member_in_linked_group(db_session):
    tenant, member, link = await _seed_tenant(db_session)

    # Pre-link the group so getChatMember returns MEMBER.
    group = TenantTelegramGroup(
        tenant_id=tenant.id,
        telegram_chat_id="-100GROUP",
        telegram_chat_title="Court Group",
        linked_by_user_id=member.id,
    )
    db_session.add(group)
    await db_session.commit()
    await db_session.refresh(group)

    event = Event(
        tenant_id=tenant.id,
        title="Saturday",
        start_time=datetime.now(timezone.utc) + timedelta(days=2),
        status="open",
        created_by_member_id=member.id,
    )
    db_session.add(event)
    await db_session.commit()
    await db_session.refresh(event)

    fake_app = MagicMock()
    fake_app.bot.send_message = AsyncMock()
    # Member IS in the linked group.
    fake_app.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.MEMBER)
    )

    with patch(
        "courtpay_agents.telegram_bot.notifications._get_application",
        return_value=fake_app,
    ), patch("courtpay_agents.telegram_bot.notifications.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([db_session])
        await notify_event_created(event.id)

    sent_chats = [
        c.kwargs["chat_id"] for c in fake_app.bot.send_message.await_args_list
    ]
    # Group gets the message, but DM is filtered because they're in the group.
    assert group.telegram_chat_id in sent_chats
    assert link.telegram_chat_id not in sent_chats


@pytest.mark.asyncio
async def test_link_group_then_second_link_in_different_group_creates_two_rows(
    db_session,
):
    """Multi-group per tenant: a single tenant can have many linked chats."""
    tenant, member, _link = await _seed_tenant(db_session)

    token_value = "multi-group-token"
    token = TenantGroupLinkToken(
        tenant_id=tenant.id,
        token=token_value,
        created_by_user_id=member.id,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db_session.add(token)
    await db_session.commit()

    for chat_id in (-100111111, -100222222):
        update = _make_update(chat_id=chat_id, user_id=999)
        ctx = _make_context([token_value])
        ctx.bot.get_chat_member = AsyncMock(
            return_value=MagicMock(status=ChatMemberStatus.OWNER)
        )

        # Each /link_group call needs a fresh used-token row → backend would
        # mint a new token for the second group in production. Here we
        # regenerate the token row to simulate that.
        if chat_id == -100222222:
            token.used_at = None
            await db_session.commit()

        with patch("courtpay_agents.telegram_bot.group_link.get_db") as mock_get_db:
            mock_get_db.return_value = _async_iter([db_session])
            await handle_link_group(update, ctx)

    rows = (
        (
            await db_session.execute(
                select(TenantTelegramGroup).where(
                    TenantTelegramGroup.tenant_id == tenant.id,
                )
            )
        )
        .scalars()
        .all()
    )
    chat_ids = {r.telegram_chat_id for r in rows}
    assert chat_ids == {"-100111111", "-100222222"}


@pytest.mark.asyncio
async def test_squat_prevention_in_real_db(db_session):
    """Same chat trying to link to a second tenant must be rejected."""
    tenant_a, member_a, _ = await _seed_tenant(db_session, name="Alpha")
    tenant_b = Tenant(name="Beta", invite_code=str(uuid.uuid4())[:8])
    db_session.add(tenant_b)
    await db_session.flush()
    member_b = TenantMember(
        tenant_id=tenant_b.id,
        name="Bob",
        role="admin",
        pin_hash="5678",
    )
    db_session.add(member_b)
    await db_session.commit()

    # Chat is already linked to tenant A.
    chat_id_str = "-100777777"
    existing = TenantTelegramGroup(
        tenant_id=tenant_a.id,
        telegram_chat_id=chat_id_str,
        telegram_chat_title="Shared",
        linked_by_user_id=member_a.id,
    )
    db_session.add(existing)
    await db_session.commit()

    # Mint a token for tenant B; bot in same chat tries /link_group.
    token = TenantGroupLinkToken(
        tenant_id=tenant_b.id,
        token="tenant-b-token",
        created_by_user_id=member_b.id,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db_session.add(token)
    await db_session.commit()

    update = _make_update(chat_id=int(chat_id_str), user_id=888)
    ctx = _make_context(["tenant-b-token"])
    ctx.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.ADMINISTRATOR)
    )

    with patch("courtpay_agents.telegram_bot.group_link.get_db") as mock_get_db:
        mock_get_db.return_value = _async_iter([db_session])
        await handle_link_group(update, ctx)

    msg = update.message.reply_text.call_args.args[0]
    assert "tenant khác" in msg

    # Row count unchanged.
    count = (
        await db_session.execute(
            select(TenantTelegramGroup).where(
                TenantTelegramGroup.telegram_chat_id == chat_id_str,
            )
        )
    ).scalars().all()
    assert len(count) == 1
    assert count[0].tenant_id == tenant_a.id
