from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class BankConfigCreate(BaseModel):
    bank_bin: str
    bank_account_number: str
    bank_account_name: str
    label: str | None = None
    is_default: bool = False


class BankConfigUpdate(BaseModel):
    bank_bin: str | None = None
    bank_account_number: str | None = None
    bank_account_name: str | None = None
    label: str | None = None
    is_default: bool | None = None


class BankConfigResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    bank_bin: str
    bank_name: str
    bank_short_name: str
    bank_account_number: str
    bank_account_name: str
    label: str | None
    is_default: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class BankOption(BaseModel):
    id: int
    name: str
    code: str
    bin: str
    shortName: str
