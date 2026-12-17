"""Pydantic schemas for settlement endpoints."""

import uuid
from datetime import datetime
from pydantic import BaseModel


class SettlementCreateRequest(BaseModel):
    to_member_id: uuid.UUID
    bank_config_id: uuid.UUID | None = None
    from_member_id: uuid.UUID | None = None  # admin only
    # Net both directions between the pair before creating the batch.
    net: bool = False


class SettlementConfirmRequest(BaseModel):
    paid_amount: int


class DebtPairResponse(BaseModel):
    to_member_id: uuid.UUID
    to_member_name: str
    total_amount: int
    paid_amount: int = 0
    remaining_amount: int
    transfer_count: int
    transfers: list["TransferInPair"] = []

    model_config = {"from_attributes": True}


class TransferInPair(BaseModel):
    id: uuid.UUID
    amount: int
    paid_amount: int = 0
    remaining_amount: int
    description: str | None = None
    status: str
    created_at: datetime
    cash_out_id: uuid.UUID | None = None
    cash_out_title: str | None = None

    model_config = {"from_attributes": True}


# Resolve forward reference after TransferInPair is defined
DebtPairResponse.model_rebuild()


class SettlementBatchResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    from_member_id: uuid.UUID
    to_member_id: uuid.UUID
    total_amount: int
    transfer_count: int
    status: str
    bank_config_id: uuid.UUID | None = None
    paid_at: str | None = None
    created_by: uuid.UUID
    transfer_ids: list[uuid.UUID] = []
    paid_amount: int = 0
    remaining_amount: int = 0
    from_member_name: str = ""
    to_member_name: str = ""
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class SettlementQrResponse(BaseModel):
    batch: SettlementBatchResponse
    qr_payload: str | None = None
    # The reference encoded in the QR, also used as the transfer memo in the
    # app-launcher link (`BM…` / `STL…`, ASCII and within 40 characters).
    transfer_content: str | None = None
    bank_details: dict | None = None
    # The debtor's *deliverable* address, and why it is missing when it is.
    # Mirrors the notification policy: ghosts and opted-out members never get
    # an address here, so the UI can explain instead of offering a dead button.
    debtor_email: str | None = None
    debtor_email_reason: str | None = None


class SettlementPaymentRequestResponse(BaseModel):
    """One QR email was queued for the debtor.

    ``queued`` is not ``delivered``: the outbox worker sends it later.
    """

    queued: bool = True
    email: str
    remaining_amount: int
    transfer_count: int


class NetDebtPairResponse(BaseModel):
    from_member_id: uuid.UUID
    to_member_id: uuid.UUID
    from_member_name: str
    to_member_name: str
    net_amount: int

    model_config = {"from_attributes": True}


class AllPairsResponse(BaseModel):
    """Both directions of debt pairs for a single member.

    - owed: pairs where the member is the debtor (they owe counterparty).
    - owed_by: pairs where the member is the creditor (counterparty owes them).
    """

    owed: list[DebtPairResponse] = []
    owed_by: list[DebtPairResponse] = []


class BulkCreateRequest(BaseModel):
    scope: str  # "self" | "tenant"
    bank_config_id: uuid.UUID | None = None
