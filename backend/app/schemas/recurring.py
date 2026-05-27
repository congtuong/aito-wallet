import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class RecurringCashOutLineItemCreate(BaseModel):
    description: str
    quantity: int = 1
    unit_price: int
    discount_amount: int = 0
    split_type: Literal["equal", "custom", "percentage"] = "equal"
    participant_ids: list[uuid.UUID]
    custom_amounts: dict[str, int] | None = None
    percentages: dict[str, int] | None = None


class RecurringCashOutLineItemResponse(BaseModel):
    description: str
    quantity: int
    unit_price: int
    discount_amount: int
    amount: int
    split_type: str
    participant_ids: list[uuid.UUID]
    custom_amounts: dict[str, int] | None = None
    percentages: dict[str, int] | None = None


class RecurringCashOutCreate(BaseModel):
    paid_by: uuid.UUID
    title: str
    category: str  # booking, ministop, coaching, equipment, other
    discount_amount: int = 0
    line_items: list[RecurringCashOutLineItemCreate]
    cron_pattern: str  # e.g. "weekly:tue", "monthly:1"


class RecurringCashOutUpdate(BaseModel):
    paid_by: uuid.UUID | None = None
    title: str | None = None
    category: str | None = None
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
