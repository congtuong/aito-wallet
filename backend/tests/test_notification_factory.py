"""Tests for notification channel factory functions."""

from unittest.mock import MagicMock

from app.services.notifications.composite import CompositeNotificationChannel
from app.services.notifications.deferred import DeferredChannel
from app.services.notifications.email import EmailChannel
from app.services.notifications.in_app import InAppChannel
from app.services.notifications.telegram import TelegramChannel


def test_default_factory_returns_composite_with_three_channels():
    """build_default_notification_channels yields [InApp, Deferred(tg), Deferred(email)]."""
    from app.services.notifications.factory import (
        build_default_notification_channels,
    )

    session = MagicMock()
    queue = MagicMock()
    composite = build_default_notification_channels(session, queue)

    assert isinstance(composite, CompositeNotificationChannel)
    assert len(composite.channels) == 3
    assert isinstance(composite.channels[0], InAppChannel)
    assert isinstance(composite.channels[1], DeferredChannel)
    assert composite.channels[1].channel_name == "telegram"
    assert composite.channels[1].queue is queue
    assert isinstance(composite.channels[2], DeferredChannel)
    assert composite.channels[2].channel_name == "email"
    assert composite.channels[2].queue is queue


def test_inline_only_factory_returns_in_app_only():
    """build_inline_only yields [InApp] only — for worker-side reuse without re-enqueue."""
    from app.services.notifications.factory import build_inline_only

    session = MagicMock()
    composite = build_inline_only(session)

    assert isinstance(composite, CompositeNotificationChannel)
    assert len(composite.channels) == 1
    assert isinstance(composite.channels[0], InAppChannel)


def test_worker_factory_returns_three_channels_inline():
    """build_worker_channels yields [InApp, Telegram, Email] all inline — for worker
    dispatch where re-enqueue would loop (worker IS the final async context)."""
    from app.services.notifications.factory import build_worker_channels

    session = MagicMock()
    composite = build_worker_channels(session)

    assert isinstance(composite, CompositeNotificationChannel)
    assert len(composite.channels) == 3
    assert isinstance(composite.channels[0], InAppChannel)
    assert isinstance(composite.channels[1], TelegramChannel)
    assert isinstance(composite.channels[2], EmailChannel)


def test_factory_exported_from_package():
    """All factories re-exported from app.services.notifications."""
    from app.services.notifications import (
        build_default_notification_channels,
        build_inline_only,
        build_worker_channels,
    )

    assert callable(build_default_notification_channels)
    assert callable(build_inline_only)
    assert callable(build_worker_channels)
