import uuid
from datetime import datetime

from pydantic import BaseModel


class ParsedPayment(BaseModel):
    """Structured payment data extracted from webhook payload."""

    amount: int
    phone: str | None = None
    description: str | None = None
    transaction_id: str | None = None
    provider: str


class PaymentCreate(BaseModel):
    member_id: uuid.UUID
    amount: int
    source: str = "manual"
    description: str | None = None


class PaymentVerify(BaseModel):
    status: str  # verified, rejected


class PaymentResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    member_id: uuid.UUID
    amount: int
    source: str
    status: str
    description: str | None = None
    transaction_id: str | None = None
    provider: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
