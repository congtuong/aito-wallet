import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, StrictInt, field_validator, model_validator

from courtpay.schemas.line_item_slots import validate_participant_slots
from courtpay.shared.money import MAX_LINE_QUANTITY, MAX_VND


class CashOutLineItemCreate(BaseModel):
    description: str = Field(..., max_length=200)
    quantity: Decimal = Field(
        Decimal(1), gt=0, le=MAX_LINE_QUANTITY, max_digits=9, decimal_places=3
    )
    unit_price: int = Field(..., gt=0, le=MAX_VND)
    discount_amount: int = Field(0, ge=0, le=MAX_VND)
    split_type: Literal["equal", "custom", "percentage"] = "equal"
    participant_ids: list[uuid.UUID]
    custom_amounts: dict[str, int] | None = None
    percentages: dict[str, int] | None = None
    participant_slots: dict[str, StrictInt] | None = None

    @field_validator("participant_ids")
    @classmethod
    def validate_participants(cls, v: list[uuid.UUID]) -> list[uuid.UUID]:
        if not v:
            raise ValueError("Each line item must have at least one participant")
        if len(set(v)) != len(v):
            raise ValueError(
                "Duplicate participants are not allowed within a line item"
            )
        return v

    @model_validator(mode="after")
    def validate_slots(self):
        validate_participant_slots(
            self.participant_slots,
            split_type=self.split_type,
            participant_ids=self.participant_ids,
        )
        return self


class CashOutLineSplitResponse(BaseModel):
    id: uuid.UUID
    cash_out_line_item_id: uuid.UUID
    member_id: uuid.UUID
    share_amount: int
    slot_count: int = 1
    created_at: datetime

    model_config = {"from_attributes": True}


class CashOutLineItemResponse(BaseModel):
    id: uuid.UUID
    cash_out_id: uuid.UUID
    description: str
    quantity: float
    unit_price: int
    discount_amount: int
    amount: int
    sort_order: int
    splits: list[CashOutLineSplitResponse] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class CashOutCreate(BaseModel):
    paid_by: uuid.UUID
    title: str | None = Field(None, max_length=200)
    category: str  # booking, ministop, coaching, equipment, other
    discount_amount: int = Field(0, ge=0, le=MAX_VND)
    total_amount: int | None = Field(None, ge=0, le=MAX_VND)
    line_items: list[CashOutLineItemCreate] = Field(..., max_length=100)
    notes: str | None = Field(None, max_length=4000)

    @field_validator("line_items")
    @classmethod
    def validate_line_items(
        cls, v: list[CashOutLineItemCreate]
    ) -> list[CashOutLineItemCreate]:
        if not v:
            raise ValueError("At least one line item is required")
        return v


class CashOutValidateRequest(BaseModel):
    """A draft cash out to dry-run. Same shape as ``CashOutCreate``."""

    paid_by: uuid.UUID
    title: str | None = None
    category: str = "other"
    discount_amount: int = 0
    total_amount: int | None = Field(None, ge=0, le=MAX_VND)
    line_items: list[CashOutLineItemCreate]
    notes: str | None = None


class CashOutValidateShare(BaseModel):
    member_id: uuid.UUID
    share_amount: int


class CashOutValidateLineItem(BaseModel):
    description: str
    quantity: float
    unit_price: int
    discount_amount: int
    amount: int
    split_type: str
    shares: list[CashOutValidateShare] = []


class CashOutValidateResponse(BaseModel):
    """The outcome of a dry run. ``valid`` is false when errors exist."""

    valid: bool
    computed_total: int
    line_items: list[CashOutValidateLineItem] = []
    errors: list[str] = []


class CashOutUpdate(BaseModel):
    paid_by: uuid.UUID | None = None
    title: str | None = Field(None, max_length=200)
    category: str | None = None  # booking, ministop, coaching, equipment, other
    discount_amount: int | None = None
    line_items: list[CashOutLineItemCreate] | None = None
    notes: str | None = None


class CashOutApprovalResponse(BaseModel):
    member_id: uuid.UUID
    decision: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CashOutResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_by: uuid.UUID
    paid_by: uuid.UUID
    title: str
    category: str
    total_amount: int
    discount_amount: int
    status: str
    notes: str | None = None
    line_items: list[CashOutLineItemResponse] = []
    approvals: list[CashOutApprovalResponse] = []
    approvals_required: int = 0
    approvals_count: int = 0
    rejections_count: int = 0
    created_at: datetime
    closed_at: datetime | None = None

    model_config = {"from_attributes": True}


class CashOutMemberShareResponse(BaseModel):
    cash_out_id: uuid.UUID
    member_id: uuid.UUID
    share_amount: int


class CashOutTransferOwnership(BaseModel):
    new_paid_by: uuid.UUID
