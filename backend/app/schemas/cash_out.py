import uuid
from datetime import datetime

from pydantic import BaseModel, field_validator


class CashOutLineItemCreate(BaseModel):
    description: str
    quantity: int = 1
    unit_price: int


class CashOutLineItemResponse(BaseModel):
    id: uuid.UUID
    cash_out_id: uuid.UUID
    description: str
    quantity: int
    unit_price: int
    amount: int
    sort_order: int
    created_at: datetime

    model_config = {"from_attributes": True}


class CashOutCreate(BaseModel):
    paid_by: uuid.UUID
    title: str | None = None
    category: str  # booking, ministop, coaching, equipment, other
    line_items: list[CashOutLineItemCreate]
    split_type: str = "equal"
    participant_ids: list[uuid.UUID]
    custom_splits: dict[str, int] | None = None
    notes: str | None = None

    @field_validator("line_items")
    @classmethod
    def validate_line_items(
        cls, v: list[CashOutLineItemCreate]
    ) -> list[CashOutLineItemCreate]:
        if not v:
            raise ValueError("At least one line item is required")
        return v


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
    line_items: list[CashOutLineItemResponse] = []
    created_at: datetime
    closed_at: datetime | None = None

    model_config = {"from_attributes": True}


class ParticipantResponse(BaseModel):
    id: uuid.UUID
    cash_out_id: uuid.UUID
    member_id: uuid.UUID
    share_amount: int

    model_config = {"from_attributes": True}
