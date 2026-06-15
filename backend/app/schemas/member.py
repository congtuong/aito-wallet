import uuid
from datetime import datetime

from pydantic import BaseModel


class MemberCreate(BaseModel):
    name: str
    phone: str | None = None
    role: str = "member"


class MemberUpdate(BaseModel):
    name: str | None = None
    phone: str | None = None
    role: str | None = None
    pin: str | None = None


class MemberResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID | None = None
    name: str
    phone: str | None = None
    balance: int
    remaining_debt: int = 0
    credit: int = 0
    role: str
    joined_at: datetime
    has_pin: bool = False

    model_config = {"from_attributes": True}
