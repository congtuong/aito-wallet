"""Tests for DeferredChannel — ARQ-deferred proxy for slow notification channels."""

import logging
import uuid
from unittest.mock import AsyncMock

import pytest

from app.tasks.queue import TaskQueue


@pytest.mark.asyncio
async def test_deferred_channel_enqueues_telegram_job():
    """DeferredChannel('telegram').send enqueues send_notification_job with channel_name='telegram'."""
    from app.services.notifications.deferred import DeferredChannel

    queue = AsyncMock(spec=TaskQueue)
    channel = DeferredChannel("telegram", queue)

    member_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    await channel.send(
        member_id=member_id,
        title="T",
        message="M",
        tenant_id=tenant_id,
        type="cash_out_closed",
        notif_metadata={"share_amount": 50000},
    )

    queue.enqueue.assert_called_once()
    args, kwargs = queue.enqueue.call_args
    assert args[0] == "send_notification_job"
    assert args[1] == "telegram"
    assert args[2] == str(member_id)
    assert args[3] == "T"
    assert args[4] == "M"
    assert args[5] == str(tenant_id)
    assert args[6] == "cash_out_closed"
    assert args[7] == {"share_amount": 50000}
    assert kwargs == {}


@pytest.mark.asyncio
async def test_deferred_channel_enqueues_email_job():
    """DeferredChannel('email').send enqueues with channel_name='email'."""
    from app.services.notifications.deferred import DeferredChannel

    queue = AsyncMock(spec=TaskQueue)
    channel = DeferredChannel("email", queue)

    await channel.send(
        member_id=uuid.uuid4(),
        title="T",
        message="M",
        tenant_id=uuid.uuid4(),
        type="x",
    )

    args, _ = queue.enqueue.call_args
    assert args[0] == "send_notification_job"
    assert args[1] == "email"


@pytest.mark.asyncio
async def test_deferred_channel_returns_none():
    """DeferredChannel.send always returns None (no DB id to return)."""
    from app.services.notifications.deferred import DeferredChannel

    queue = AsyncMock(spec=TaskQueue)
    channel = DeferredChannel("telegram", queue)

    result = await channel.send(
        member_id=uuid.uuid4(),
        title="T",
        message="M",
        tenant_id=uuid.uuid4(),
        type="x",
    )

    assert result is None


@pytest.mark.asyncio
async def test_deferred_channel_swallows_enqueue_exception(caplog):
    """When enqueue raises, DeferredChannel logs error and returns None."""
    from app.services.notifications.deferred import DeferredChannel

    queue = AsyncMock(spec=TaskQueue)
    queue.enqueue.side_effect = ConnectionError("redis down")
    channel = DeferredChannel("email", queue)

    with caplog.at_level(logging.ERROR):
        result = await channel.send(
            member_id=uuid.uuid4(),
            title="T",
            message="M",
            tenant_id=uuid.uuid4(),
            type="x",
        )

    assert result is None
    assert any("Failed to enqueue" in r.message for r in caplog.records)
