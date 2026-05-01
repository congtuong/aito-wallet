import uuid
from datetime import datetime

from pydantic import BaseModel


class TransferCreate(BaseModel):
    from_member_id: uuid.UUID
    to_member_id: uuid.UUID
    amount: int
    description: str | None = None
    split_id: uuid.UUID | None = None


class TransferResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    cash_out_id: uuid.UUID | None = None
    from_member_id: uuid.UUID | None = None
    to_member_id: uuid.UUID
    amount: int
    description: str | None = None
    created_by: uuid.UUID
    status: str
    settlement_method: str
    source: str = "manual"
    verified_by: uuid.UUID | None = None
    completed_at: datetime | None = None
    settled_by_webhook_id: uuid.UUID | None = None
    split_id: uuid.UUID | None = None
    created_at: datetime
    from_member_name: str | None = None
    to_member_name: str | None = None

    @classmethod
    def model_validate(cls, obj, **kwargs):
        res = super().model_validate(obj, **kwargs)
        if hasattr(obj, "from_member") and obj.from_member:
            res.from_member_name = obj.from_member.name
        if hasattr(obj, "to_member") and obj.to_member:
            res.to_member_name = obj.to_member.name
        return res

    model_config = {"from_attributes": True}


class DebtSummary(BaseModel):
    total_pending_amount: int
    pending_count: int
    progressing_count: int
    my_pending_amount: int = 0
