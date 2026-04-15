import uuid
from datetime import datetime

from pydantic import BaseModel


class RecurringCashOutCreate(BaseModel):
    paid_by: uuid.UUID
    title: str
    category: str  # booking, ministop, coaching, equipment, other
    total_amount: int
    split_type: str = "equal"
    participant_ids: list[uuid.UUID]
    custom_splits: dict[str, int] | None = None
    cron_pattern: str  # e.g. "weekly:tue", "monthly:1"


class RecurringCashOutUpdate(BaseModel):
    title: str | None = None
    total_amount: int | None = None
    split_type: str | None = None
    participant_ids: list[uuid.UUID] | None = None
    custom_splits: dict[str, int] | None = None
    cron_pattern: str | None = None


class RecurringCashOutResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_by: uuid.UUID
    paid_by: uuid.UUID
    title: str
    category: str
    total_amount: int
    split_type: str
    participant_ids: list[uuid.UUID]
    custom_splits: dict[str, int] | None = None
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
