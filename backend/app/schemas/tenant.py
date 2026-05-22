import uuid
from datetime import datetime

from pydantic import BaseModel


class TenantCreate(BaseModel):
    name: str
    pin: str | None = None


class TenantJoin(BaseModel):
    invite_code: str
    pin: str | None = None


class TenantSetPin(BaseModel):
    pin: str  # 4-digit numeric string


class TenantUpdate(BaseModel):
    name: str | None = None


class TenantResponse(BaseModel):
    id: uuid.UUID
    name: str
    invite_code: str
    has_pin: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}
