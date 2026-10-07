import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.phone import PhoneStr


class MemberUpdate(BaseModel):
    name: str | None = None
    phone: PhoneStr = None
    role: str | None = None


class MemberResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    name: str
    phone: str | None = None
    balance: int
    remaining_debt: int = 0
    credit: int = 0
    role: str
    joined_at: datetime
    archived_at: datetime | None = None

    model_config = {"from_attributes": True}
