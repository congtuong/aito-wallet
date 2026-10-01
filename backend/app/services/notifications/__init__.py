"""Notifications service — re-exports.

Outbox-based notification delivery. Domain code calls
``NotificationOutbox.enqueue`` to insert notification rows in the same
transaction as the triggering business event; the worker cron drains
pending rows and dispatches via the channel dispatchers.
"""
