import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class TenantCreate(BaseModel):
    name: str
    pin: str | None = None


class TenantJoin(BaseModel):
    invite_code: str
    pin: str | None = None


class TenantSetPin(BaseModel):
    pin: str = Field(
        ..., min_length=6, max_length=6, pattern=r"^\d{6}$"
    )  # 6-digit numeric string


class TenantUpdate(BaseModel):
    name: str | None = None


class TenantResponse(BaseModel):
    id: uuid.UUID
    name: str
    invite_code: str
    has_pin: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


class TenantListResponse(BaseModel):
    """Tenant shape returned by list endpoints. `invite_code` is intentionally
    omitted — anyone who can list tenants can otherwise see every tenant's
    invite code. Use single-tenant GET (`/tenants/{id}`) for invite_code."""

    id: uuid.UUID
    name: str
    has_pin: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}
