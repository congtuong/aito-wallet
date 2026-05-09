import uuid
from datetime import datetime

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    member_id: uuid.UUID
    type: str
    title: str
    message: str | None = None
    tenant_name: str | None = None
    notif_metadata: dict | None = None
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}
