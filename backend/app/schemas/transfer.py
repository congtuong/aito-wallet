import uuid
from datetime import datetime

from pydantic import BaseModel


class TransferCreate(BaseModel):
    from_member_id: uuid.UUID
    to_member_id: uuid.UUID
    amount: int
    description: str | None = None


class TransferResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    from_member_id: uuid.UUID
    to_member_id: uuid.UUID
    amount: int
    description: str | None = None
    created_by: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}
