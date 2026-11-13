"""Actionable notifications — the action contract producers write.

``SPECS`` owns the decision types: which actions they carry, which target the
action applies to, and where each audience (staff vs member portal) reads it.
Adding a decision notification means adding one entry there.
"""

from dataclasses import asdict, dataclass
from typing import Literal

from courtpay.services.notifications.actions.specs import (
    ACTION_SPECS,
    TARGET_KEYS,
    links_for,
    target_for,
)


@dataclass
class NotificationAction:
    id: str
    label: str
    url: str
    method: Literal["GET", "POST", "PUT", "DELETE", "PATCH"] = "POST"
    variant: Literal[
        "default", "primary", "destructive", "outline", "secondary", "ghost", "link"
    ] = "default"
    payload: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class NotificationMetadata:
    def __init__(self, actions: list[NotificationAction] | None = None):
        self.actions = actions or []

    def to_dict(self) -> dict:
        return {"actions": [action.to_dict() for action in self.actions]}


__all__ = [
    "ACTION_SPECS",
    "NotificationAction",
    "NotificationMetadata",
    "TARGET_KEYS",
    "links_for",
    "target_for",
]
