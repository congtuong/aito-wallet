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
    # Ghost rows have ``user_id IS NULL``; the row exists pre-account and
    # only links to a User once a real user registers with a matching phone.
    user_id: uuid.UUID | None = None
    name: str
    phone: str | None = None
    balance: int
    remaining_debt: int = 0
    credit: int = 0
    role: str
    joined_at: datetime
    archived_at: datetime | None = None
    # PIN auth state — populated only for rows that have a PIN set
    # (ghosts + real-user rows opted into alternate auth). Never
    # exposed in plaintext; this is just a marker so the UI can
    # surface a "PIN login" hint next to the member.
    pin_hash: str | None = None

    model_config = {"from_attributes": True}


class ResetPinResponse(BaseModel):
    """Response body for admin-initiated PIN reset.

    The plaintext PIN is returned **once** so the admin can share it
    out-of-band. The backend never stores or returns the plaintext
    again — only the bcrypt hash.
    """

    member_id: uuid.UUID
    pin: str
