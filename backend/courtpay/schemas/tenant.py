import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class TenantCreate(BaseModel):
    name: str
    pin: str | None = None


class TenantJoin(BaseModel):
    invite_code: str | None = None
    pin: str | None = None
    # Share-portal auto-join: when the user arrived via /t/<tid>/share?share_token=…
    # the frontend forwards both the share_token (constant-time matched against
    # tenant.share_token) and the tenant_id so the backend can attach the
    # membership without needing the invite_code. Required together: missing
    # share_token → 400; mismatched tenant_id → 403.
    share_token: str | None = None
    tenant_id: uuid.UUID | None = None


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
