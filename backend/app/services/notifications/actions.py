from dataclasses import dataclass, asdict
from typing import Literal, List, Optional


@dataclass
class NotificationAction:
    id: str
    label: str
    url: str
    method: Literal["GET", "POST", "PUT", "DELETE", "PATCH"] = "POST"
    variant: Literal[
        "default", "primary", "destructive", "outline", "secondary", "ghost", "link"
    ] = "default"
    payload: Optional[dict] = None

    def to_dict(self) -> dict:
        return asdict(self)


class NotificationMetadata:
    def __init__(self, actions: List[NotificationAction] = None):
        self.actions = actions or []

    def to_dict(self) -> dict:
        return {"actions": [action.to_dict() for action in self.actions]}
