import uuid
from datetime import datetime

from pydantic import BaseModel, computed_field

from app.schemas.phone import PhoneStr


class MemberCreate(BaseModel):
    name: str
    phone: PhoneStr = None
    role: str = "member"


class MemberUpdate(BaseModel):
    name: str | None = None
    phone: PhoneStr = None
    role: str | None = None
    pin: str | None = None


class LinkedUserResponse(BaseModel):
    """Minimal user shape embedded on MemberResponse for ghost linking UI."""

    id: uuid.UUID
    name: str
    email: str
    avatar_url: str | None = None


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
    # Phase 05 additive fields — populated by the router for ghost linking.
    linked_user: LinkedUserResponse | None = None
    archived_at: datetime | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_ghost(self) -> bool:
        """Computed: a member is a ghost when no user account is linked yet."""
        return self.user_id is None

    model_config = {"from_attributes": True}