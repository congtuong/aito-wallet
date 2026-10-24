"""Tests for /event /events /events_week command handlers + formatters."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from courtpay_agents.models.event import Event
from courtpay_agents.telegram_bot.event_commands import (
    handle_event,
    handle_events,
    handle_events_week,
)
from courtpay_agents.telegram_bot.event_views import (
    event_detail_url,
    format_event_card,
    format_event_list,
)


# ─────────────────────────── helpers ───────────────────────────


def _make_update():
    update = MagicMock()
    update.effective_user = MagicMock(id=987654321)
    update.message = AsyncMock()
    return update


def _make_event(
    *,
    title: str = "Sunday Badminton",
    start_hours: int = 24,
    end_hours: int = 27,
    status: str = "open",
    description: str | None = "Bring rackets.",
    location: str | None = "Court A",
    tenant_id: uuid.UUID | None = None,
) -> Event:
    now = datetime.now(timezone.utc)
    e = Event(
        tenant_id=tenant_id or uuid.uuid4(),
        title=title,
        description=description,
        start_time=now + timedelta(hours=start_hours),
        end_time=now + timedelta(hours=end_hours),
        location=location,
        status=status,
    )
    e.id = uuid.uuid4()
    return e


def _linked_info(tenant_id: uuid.UUID | None = None, member_id: uuid.UUID | None = None):
    return {
        "id": str(member_id or uuid.uuid4()),
        "tenant_id": str(tenant_id or uuid.uuid4()),
        "member_name": "Alice",
    }


async def _async_iter(items):
    for item in items:
        yield item


# ─────────────────────────── formatter tests (pure) ───────────────────────────


def test_format_event_card_includes_core_lines():
    e = _make_event()
    out = format_event_card(e, vote_count=3)
    assert e.title in out
    assert "Court A" in out
    assert "🟢" in out
    assert "<i>open</i>" in out
    assert "3" in out  # vote count
    assert "Bring rackets." in out  # description
    assert str(e.id) in out


def test_format_event_card_handles_missing_optionals():
    e = _make_event(description=None, location=None, status="converted")
    out = format_event_card(e)
    assert "—" in out  # for null location
    assert "✅" in out


def test_format_event_list_empty():
    assert "📭" in format_event_list([])


def test_format_event_list_renders_each():
    e1 = _make_event(title="A")
    e2 = _make_event(title="B")
    out = format_event_list([e1, e2])
    assert "A" in out and "B" in out
    assert "1." in out and "2." in out


def test_event_detail_url_uses_settings_base():
    url = event_detail_url(uuid.UUID("11111111-2222-3333-4444-555555555555"))
    # base from settings; just assert path is appended
    assert url.endswith("/events/11111111-2222-3333-4444-555555555555")


# ─────────────────────────── /event tests ───────────────────────────


@pytest.mark.asyncio
async def test_event_no_args_shows_usage():
    update = _make_update()
    ctx = MagicMock()
    ctx.args = []
    await handle_event(update, ctx)
    update.message.reply_text.assert_called_once()
    assert "Cách dùng" in update.message.reply_text.call_args.args[0]


@pytest.mark.asyncio
async def test_event_invalid_uuid_rejected():
    update = _make_update()
    ctx = MagicMock()
    ctx.args = ["not-a-uuid"]
    await handle_event(update, ctx)
    assert "ID không hợp lệ" in update.message.reply_text.call_args.args[0]


@pytest.mark.asyncio
async def test_event_unlinked_member():
    update = _make_update()
    ctx = MagicMock()
    ctx.args = [str(uuid.uuid4())]
    fake_db = AsyncMock()
    with patch("courtpay_agents.telegram_bot.event_commands.get_db") as mock_get_db, patch(
        "courtpay_agents.telegram_bot.event_commands.get_linked_member",
        new=AsyncMock(return_value=None),
    ):
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_event(update, ctx)
    assert "chưa liên kết" in update.message.reply_text.call_args.args[0]


@pytest.mark.asyncio
async def test_event_renders_card_and_button_for_matching_tenant():
    update = _make_update()
    ctx = MagicMock()
    e = _make_event()
    ctx.args = [str(e.id)]

    fake_db = AsyncMock()
    fake_db.get = AsyncMock(return_value=e)
    fake_db.execute = AsyncMock(
        return_value=MagicMock(all=MagicMock(return_value=[]))
    )

    info = _linked_info(tenant_id=e.tenant_id)

    async def fake_get_linked_member(db, telegram_user_id):
        return info

    with patch("courtpay_agents.telegram_bot.event_commands.get_db") as mock_get_db, patch(
        "courtpay_agents.telegram_bot.event_commands.get_linked_member",
        side_effect=fake_get_linked_member,
    ):
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_event(update, ctx)

    # Two replies: card text + button.
    assert update.message.reply_text.call_count == 2
    card_text = update.message.reply_text.call_args_list[0].args[0]
    assert e.title in card_text
    button_msg = update.message.reply_text.call_args_list[1]
    assert button_msg.kwargs.get("reply_markup") is not None


@pytest.mark.asyncio
async def test_event_rejects_other_tenant_event():
    update = _make_update()
    ctx = MagicMock()
    e = _make_event()
    ctx.args = [str(e.id)]

    fake_db = AsyncMock()
    fake_db.get = AsyncMock(return_value=e)

    info = _linked_info(tenant_id=uuid.uuid4())  # different tenant

    async def fake_get_linked_member(db, telegram_user_id):
        return info

    with patch("courtpay_agents.telegram_bot.event_commands.get_db") as mock_get_db, patch(
        "courtpay_agents.telegram_bot.event_commands.get_linked_member",
        side_effect=fake_get_linked_member,
    ):
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_event(update, ctx)
    assert "Không tìm thấy" in update.message.reply_text.call_args.args[0]


# ─────────────────────────── /events tests ───────────────────────────


@pytest.mark.asyncio
async def test_events_empty_list_message():
    update = _make_update()
    ctx = MagicMock()
    fake_db = AsyncMock()

    fake_scalars = MagicMock()
    fake_scalars.all = MagicMock(return_value=[])
    fake_db.execute = AsyncMock(return_value=MagicMock(scalars=MagicMock(return_value=fake_scalars)))

    info = _linked_info()

    async def fake_get_linked_member(db, telegram_user_id):
        return info

    with patch("courtpay_agents.telegram_bot.event_commands.get_db") as mock_get_db, patch(
        "courtpay_agents.telegram_bot.event_commands.get_linked_member",
        side_effect=fake_get_linked_member,
    ):
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_events(update, ctx)

    text = update.message.reply_text.call_args.args[0]
    assert "📭" in text


@pytest.mark.asyncio
async def test_events_renders_list_and_button():
    update = _make_update()
    ctx = MagicMock()
    e = _make_event()

    fake_db = AsyncMock()
    fake_scalars = MagicMock()
    fake_scalars.all = MagicMock(return_value=[e])
    fake_db.execute = AsyncMock(return_value=MagicMock(scalars=MagicMock(return_value=fake_scalars)))

    info = _linked_info(tenant_id=e.tenant_id)

    async def fake_get_linked_member(db, telegram_user_id):
        return info

    with patch("courtpay_agents.telegram_bot.event_commands.get_db") as mock_get_db, patch(
        "courtpay_agents.telegram_bot.event_commands.get_linked_member",
        side_effect=fake_get_linked_member,
    ):
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_events(update, ctx)

    assert update.message.reply_text.call_count == 2
    # First reply: list. Second reply: button.
    button_msg = update.message.reply_text.call_args_list[1]
    assert button_msg.kwargs.get("reply_markup") is not None


# ─────────────────────────── /events_week tests ───────────────────────────


@pytest.mark.asyncio
async def test_events_week_filters_within_window():
    update = _make_update()
    ctx = MagicMock()

    fake_db = AsyncMock()
    fake_scalars = MagicMock()
    fake_scalars.all = MagicMock(return_value=[])
    fake_db.execute = AsyncMock(return_value=MagicMock(scalars=MagicMock(return_value=fake_scalars)))

    info = _linked_info()

    async def fake_get_linked_member(db, telegram_user_id):
        return info

    with patch("courtpay_agents.telegram_bot.event_commands.get_db") as mock_get_db, patch(
        "courtpay_agents.telegram_bot.event_commands.get_linked_member",
        side_effect=fake_get_linked_member,
    ):
        mock_get_db.return_value = _async_iter([fake_db])
        await handle_events_week(update, ctx)
    text = update.message.reply_text.call_args.args[0]
    assert "📭" in text
