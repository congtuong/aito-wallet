"""Pydantic schemas for settlement endpoints."""

import uuid
from pydantic import BaseModel


class SettlementCreateRequest(BaseModel):
    to_member_id: uuid.UUID
    bank_config_id: uuid.UUID | None = None
    from_member_id: uuid.UUID | None = None  # admin only


class SettlementConfirmRequest(BaseModel):
    paid_amount: int


class DebtPairResponse(BaseModel):
    to_member_id: uuid.UUID
    to_member_name: str
    total_amount: int
    paid_amount: int = 0
    remaining_amount: int
    transfer_count: int

    model_config = {"from_attributes": True}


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

    model_config = {"from_attributes": True}


class SettlementQrResponse(BaseModel):
    batch: SettlementBatchResponse
    qr_payload: str | None = None
    bank_details: dict | None = None


class NetDebtPairResponse(BaseModel):
    from_member_id: uuid.UUID
    to_member_id: uuid.UUID
    from_member_name: str
    to_member_name: str
    net_amount: int

    model_config = {"from_attributes": True}


class BulkCreateRequest(BaseModel):
    scope: str  # "self" | "tenant"
    bank_config_id: uuid.UUID | None = None
