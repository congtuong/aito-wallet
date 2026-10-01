"""Schemas for tenant ↔ Telegram group linkage."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class TenantGroupLinkTokenResponse(BaseModel):
    """Returned from POST /tenants/{id}/telegram/group-link-token."""

    token: str
    expires_at: datetime


class TenantTelegramGroupResponse(BaseModel):
    """Read-only summary of a linked group."""

    id: uuid.UUID
    telegram_chat_id: str
    telegram_chat_title: Optional[str] = None
    linked_at: datetime
    linked_by_user_id: Optional[uuid.UUID] = None
