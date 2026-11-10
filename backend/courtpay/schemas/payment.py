import uuid
from datetime import datetime

from pydantic import BaseModel


class ParsedPayment(BaseModel):
    """Structured payment data extracted from webhook payload."""

    amount: int
    phone: str | None = None
    content: str | None = None
    description: str | None = None
    code: str | None = None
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
    from_member_id: uuid.UUID | None = None
    to_member_id: uuid.UUID
    amount: int
    source: str
    status: str
    description: str | None = None
    verified_by: uuid.UUID | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class BankTransferQRRequest(BaseModel):
    transfer_id: uuid.UUID
    bank_config_id: uuid.UUID | None = None


class BankTransferQRResponse(BaseModel):
    transfer_id: uuid.UUID
    tenant_id: uuid.UUID
    payer_member_id: uuid.UUID | None
    receiver_member_id: uuid.UUID
    amount: int
    paid_amount: int = 0
    remaining_amount: int
    description: str | None = None
    transfer_content: str
    status: str
    bank_bin: str
    bank_account_number: str
    bank_account_name: str
    qr_payload: str
    created_at: datetime
