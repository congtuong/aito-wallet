import uuid
from datetime import datetime

from pydantic import BaseModel


class CashOutCreate(BaseModel):
    paid_by: uuid.UUID
    title: str
    category: str  # booking, ministop, coaching, equipment, other
    total_amount: int
    split_type: str = "equal"
    participant_ids: list[uuid.UUID]
    custom_splits: dict[str, int] | None = None
    notes: str | None = None


class CashOutUpdate(BaseModel):
    title: str | None = None
    participant_ids: list[uuid.UUID] | None = None
    custom_splits: dict[str, int] | None = None
    notes: str | None = None


class CashOutResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_by: uuid.UUID
    paid_by: uuid.UUID
    title: str
    category: str
    total_amount: int
    split_type: str
    status: str
    notes: str | None = None
    created_at: datetime
    closed_at: datetime | None = None

    model_config = {"from_attributes": True}


class ParticipantResponse(BaseModel):
    id: uuid.UUID
    cash_out_id: uuid.UUID
    member_id: uuid.UUID
    share_amount: int

    model_config = {"from_attributes": True}
