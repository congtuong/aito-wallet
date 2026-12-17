import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, StrictInt, model_validator

from courtpay.schemas.line_item_slots import validate_participant_slots
from courtpay.shared.money import MAX_LINE_QUANTITY, MAX_VND


class RecurringCashOutLineItemCreate(BaseModel):
    description: str = Field(..., max_length=200)
    quantity: Decimal = Field(
        Decimal(1), gt=0, le=MAX_LINE_QUANTITY, max_digits=9, decimal_places=3
    )
    unit_price: int = Field(..., gt=0, le=MAX_VND)
    discount_amount: int = Field(0, ge=0, le=MAX_VND)
    split_type: Literal["equal", "custom", "percentage"] = "equal"
    participant_ids: list[uuid.UUID]
    participant_names: list[str] | None = None
    custom_amounts: dict[str, int] | None = None
    percentages: dict[str, int] | None = None
    participant_slots: dict[str, StrictInt] | None = None

    @model_validator(mode="after")
    def validate_slots(self):
        validate_participant_slots(
            self.participant_slots,
            split_type=self.split_type,
            participant_ids=self.participant_ids,
        )
        return self


class RecurringCashOutLineItemResponse(BaseModel):
    description: str
    quantity: float
    unit_price: int
    discount_amount: int
    amount: int
    split_type: str
    participant_ids: list[uuid.UUID]
    participant_names: list[str] | None = None
    custom_amounts: dict[str, int] | None = None
    percentages: dict[str, int] | None = None
    participant_slots: dict[str, StrictInt] | None = None


class RecurringCashOutCreate(BaseModel):
    paid_by: uuid.UUID
    title: str = Field(..., max_length=200)
    category: str  # booking, ministop, coaching, equipment, other
    discount_amount: int = Field(0, ge=0, le=MAX_VND)
    line_items: list[RecurringCashOutLineItemCreate] = Field(..., max_length=100)
    cron_pattern: str = Field(..., max_length=40)  # e.g. "weekly:tue"


class RecurringCashOutUpdate(BaseModel):
    paid_by: uuid.UUID | None = None
    title: str | None = None
    category: str | None = None
    total_amount: int | None = Field(None, gt=0, le=MAX_VND)
    discount_amount: int | None = None
    line_items: list[RecurringCashOutLineItemCreate] | None = None
    cron_pattern: str | None = None


class RecurringCashOutResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_by: uuid.UUID
    paid_by: uuid.UUID
    title: str
    category: str
    total_amount: int
    discount_amount: int
    line_items: list[RecurringCashOutLineItemResponse]
    cron_pattern: str
    next_run: datetime | None = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CashOutFromRecurringResponse(BaseModel):
    """Response when a cash out is created from recurring execution."""

    cash_out_id: uuid.UUID
    recurring_id: uuid.UUID
    next_run: datetime
