"""Tests for the multi-group fan-out + DM fallback notifier."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from telegram.constants import ChatMemberStatus

from courtpay_agents.models.event import Event
from courtpay_agents.models.telegram_link import TelegramLink
from courtpay_agents.models.tenant_telegram_group import TenantTelegramGroup
from courtpay_agents.telegram_bot.notifications import (
    notify_event_attendees,
    notify_event_closed,
    notify_event_created,
    notify_event_voted,
)


# ─────────────────────────── helpers ───────────────────────────


def _make_event(tenant_id: uuid.UUID | None = None) -> Event:
    e = Event(
        tenant_id=tenant_id or uuid.uuid4(),
        title="Sunday Match",
        description=None,
        start_time=datetime.now(timezone.utc) + timedelta(days=1),
        end_time=None,
        location="Court A",
        status="open",
    )
    e.id = uuid.uuid4()
    return e


def _make_dm_link(tenant_id: uuid.UUID) -> TelegramLink:
    link = MagicMock(spec=TelegramLink)
    link.id = uuid.uuid4()
    link.tenant_id = tenant_id
    link.telegram_user_id = "987654321"
    link.telegram_chat_id = "111111"
    return link


def _make_group(tenant_id: uuid.UUID, chat_id: str = "-1001") -> TenantTelegramGroup:
    g = MagicMock(spec=TenantTelegramGroup)
    g.id = uuid.uuid4()
    g.tenant_id = tenant_id
    g.telegram_chat_id = chat_id
    return g


class _FakeApp:
    """Stand-in for the telegram Application + bot."""

    def __init__(self):
        self.bot = MagicMock()
        self.bot.send_message = AsyncMock()
        self.bot.get_chat_member = AsyncMock()
        self.sent_chats: list[str | int] = []
        self.member_checks: list[str] = []

    async def send(self, chat_id, **kwargs):
        self.sent_chats.append(chat_id)
        await self.bot.send_message(chat_id=chat_id, **kwargs)

    async def get_member(self, chat_id, user_id):
        self.member_checks.append(chat_id)
        return await self.bot.get_chat_member(chat_id=chat_id, user_id=user_id)


async def _patch_db(db_session):
    """Patch get_db in the notifications module to yield `db_session`."""
    async def _gen():
        yield db_session

    return patch("courtpay_agents.telegram_bot.notifications.get_db", _gen)


def _scalar_result(value):
    r = MagicMock()
    r.scalar_one_or_none = MagicMock(return_value=value)
    return r


# ─────────────────────────── tests ───────────────────────────


@pytest.mark.asyncio
async def test_notify_created_fans_out_to_all_groups_and_dms_when_no_groups():
    event = _make_event()
    group = _make_group(event.tenant_id)
    dm = _make_dm_link(event.tenant_id)

    db = MagicMock()
    db.get = AsyncMock(return_value=event)
    # DM link query → 1 row; group query → 1 row.
    db.execute = AsyncMock(
        side_effect=[
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[dm])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[group])))),
        ]
    )

    fake_app = _FakeApp()
    # Default: member is LEFT in any group, so DM is NOT skipped.
    fake_app.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status=ChatMemberStatus.LEFT)
    )

    with patch(
        "courtpay_agents.telegram_bot.notifications._get_application",
        return_value=fake_app,
    ), await _patch_db(db):
        await notify_event_created(event.id)

    # Group chat and DM chat both received exactly one send_message.
    sent_targets = [
        call.kwargs["chat_id"]
        for call in fake_app.bot.send_message.await_args_list
    ]
    assert group.telegram_chat_id in sent_targets
    assert dm.telegram_chat_id in sent_targets


@pytest.mark.asyncio
async def test_notify_skips_dm_when_member_in_any_group():
    event = _make_event()
    group_a = _make_group(event.tenant_id, chat_id="-100A")
    group_b = _make_group(event.tenant_id, chat_id="-100B")
    dm_in_group = _make_dm_link(event.tenant_id)
    dm_in_group.telegram_user_id = "11111"
    dm_not_in_group = _make_dm_link(event.tenant_id)
    dm_not_in_group.telegram_user_id = "22222"

    db = MagicMock()
    db.get = AsyncMock(return_value=event)
    db.execute = AsyncMock(
        side_effect=[
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[dm_in_group, dm_not_in_group])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[group_a, group_b])))),
        ]
    )

    fake_app = _FakeApp()

    async def fake_get_member(chat_id, user_id):
        # First DM (uid=11111) is in group_a; second DM (uid=22222) is in no group.
        if chat_id == "-100A" and int(user_id) == 11111:
            return MagicMock(status=ChatMemberStatus.MEMBER)
        return MagicMock(status=ChatMemberStatus.LEFT)

    fake_app.bot.get_chat_member.side_effect = fake_get_member

    with patch(
        "courtpay_agents.telegram_bot.notifications._get_application",
        return_value=fake_app,
    ), await _patch_db(db):
        await notify_event_created(event.id)

    sent_calls = list(fake_app.bot.send_message.await_args_list)
    sent_chats = [c.kwargs["chat_id"] for c in sent_calls]
    # Count sends per chat_id (both DMs share chat_id '111111' in this test).
    send_count_per_chat: dict[str, int] = {}
    for c in sent_calls:
        send_count_per_chat[c.kwargs["chat_id"]] = send_count_per_chat.get(c.kwargs["chat_id"], 0) + 1
    assert group_a.telegram_chat_id in sent_chats
    assert group_b.telegram_chat_id in sent_chats
    # Exactly one DM send (the not-in-group one) — the in-group one was filtered.
    assert send_count_per_chat.get(dm_in_group.telegram_chat_id, 0) == 1


@pytest.mark.asyncio
async def test_notify_returns_silently_when_no_bot_app():
    event = _make_event()
    db = MagicMock()
    db.get = AsyncMock(return_value=event)
    db.execute = AsyncMock(
        side_effect=[
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
        ]
    )
    with patch(
        "courtpay_agents.telegram_bot.notifications._get_application",
        return_value=None,
    ), await _patch_db(db):
        await notify_event_attendees(event.id, "created")  # must not raise


@pytest.mark.asyncio
async def test_notify_event_not_found_is_no_op():
    db = MagicMock()
    db.get = AsyncMock(return_value=None)
    fake_app = _FakeApp()
    with patch(
        "courtpay_agents.telegram_bot.notifications._get_application",
        return_value=fake_app,
    ), await _patch_db(db):
        await notify_event_attendees(uuid.uuid4(), "created")
    fake_app.bot.send_message.assert_not_awaited()


@pytest.mark.asyncio
async def test_notify_vote_passes_vote_counts_into_template():
    event = _make_event()
    group = _make_group(event.tenant_id)
    db = MagicMock()
    db.get = AsyncMock(return_value=event)
    db.execute = AsyncMock(
        side_effect=[
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[group])))),
        ]
    )
    fake_app = _FakeApp()
    with patch(
        "courtpay_agents.telegram_bot.notifications._get_application",
        return_value=fake_app,
    ), await _patch_db(db):
        await notify_event_voted(event.id, {"yes": 5, "no": 1, "maybe": 2})

    text = fake_app.bot.send_message.await_args.kwargs["text"]
    assert "Yes 5" in text
    assert "No 1" in text
    assert "Maybe 2" in text


@pytest.mark.asyncio
async def test_notify_send_failure_does_not_propagate():
    event = _make_event()
    group = _make_group(event.tenant_id)
    db = MagicMock()
    db.get = AsyncMock(return_value=event)
    db.execute = AsyncMock(
        side_effect=[
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[group])))),
        ]
    )

    fake_app = _FakeApp()
    fake_app.bot.send_message.side_effect = Exception("boom (Telegram 429)")

    with patch(
        "courtpay_agents.telegram_bot.notifications._get_application",
        return_value=fake_app,
    ), await _patch_db(db):
        await notify_event_closed(event.id)  # must swallow


@pytest.mark.asyncio
async def test_notify_unknown_kind_raises_value_error():
    event = _make_event()
    db = MagicMock()
    db.get = AsyncMock(return_value=event)
    # Provide a non-empty DM list so the function reaches _build_text.
    dm = _make_dm_link(event.tenant_id)
    db.execute = AsyncMock(
        side_effect=[
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[dm])))),
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
        ]
    )
    with patch(
        "courtpay_agents.telegram_bot.notifications._get_application",
        return_value=_FakeApp(),
    ), await _patch_db(db):
        with pytest.raises(ValueError):
            await notify_event_attendees(event.id, "bogus")
