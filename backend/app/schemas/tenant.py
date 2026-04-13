import uuid
from datetime import datetime

from pydantic import BaseModel


class TenantCreate(BaseModel):
    name: str


class TenantJoin(BaseModel):
    invite_code: str


class TenantUpdate(BaseModel):
    name: str | None = None


class TenantResponse(BaseModel):
    id: uuid.UUID
    name: str
    invite_code: str
    created_at: datetime

    model_config = {"from_attributes": True}
