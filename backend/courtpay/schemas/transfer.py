import uuid
from datetime import datetime

from pydantic import BaseModel


class TransferCreate(BaseModel):
    """Create a pending member-to-member transfer."""

    from_member_id: uuid.UUID
    to_member_id: uuid.UUID
    amount: int
    description: str | None = None


class TransferUpdate(BaseModel):
    """Partial update of a manual transfer.

    Only the fields that are set are changed.
    """

    amount: int | None = None
    description: str | None = None
    status: str | None = None


class TransferResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    cash_out_id: uuid.UUID | None = None
    from_member_id: uuid.UUID | None = None
    to_member_id: uuid.UUID
    amount: int
    paid_amount: int = 0
    remaining_amount: int = 0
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
    #: The expense this settlement was split from, when there is one.
    cash_out_title: str | None = None

    @classmethod
    def model_validate(cls, obj, **kwargs):
        res = super().model_validate(obj, **kwargs)
        _apply_member_name(res, obj, "from_member", "from_member_name")
        _apply_member_name(res, obj, "to_member", "to_member_name")
        _apply_cash_out_title(res, obj)
        if hasattr(obj, "remaining_amount"):
            res.remaining_amount = obj.remaining_amount
        return res

    model_config = {"from_attributes": True}


class DebtSummary(BaseModel):
    total_pending_amount: int
    total_remaining_amount: int = 0
    pending_count: int
    progressing_count: int
    partially_paid_count: int = 0
    # Explicit per-status counts/amounts so callers that need a status
    # breakdown do not have to page the transfer list.
    pending_transfer_count: int = 0
    pending_transfer_amount: int = 0
    progressing_transfer_count: int = 0
    progressing_transfer_amount: int = 0
    partially_paid_transfer_count: int = 0
    partially_paid_transfer_amount: int = 0
    my_pending_amount: int = 0
    my_remaining_amount: int = 0
    my_credit: int = 0
    # Signed net position (topups + incoming remaining - outgoing remaining).
    my_balance: int = 0


def _apply_member_name(res, obj, attr: str, field: str) -> None:
    """Copy a related member's name onto the response, when one is loaded."""
    if hasattr(obj, attr):
        member = getattr(obj, attr)
        if member:
            setattr(res, field, member.name)


def _apply_cash_out_title(res, obj) -> None:
    """Copy the split's expense title onto the response, when one is loaded."""
    cash_out = getattr(obj, "cash_out", None)
    if cash_out is not None:
        res.cash_out_title = cash_out.title
