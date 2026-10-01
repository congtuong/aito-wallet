"""Notifications service — re-exports for convenient imports.

Domain services should prefer importing from this package over reaching into
specific submodules. Concrete channel classes remain importable from their
own modules for testability.
"""

from app.services.notifications.factory import (
    build_default_notification_channels,
    build_inline_only,
    build_worker_channels,
)

__all__ = [
    "build_default_notification_channels",
    "build_inline_only",
    "build_worker_channels",
]
