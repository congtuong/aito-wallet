"""Pydantic models for event MCP tools (mirrors backend/app/schemas/event.py).

Kept isolated from the FastAPI package because MCP runs in its own dependency
surface and shares no code with backend/. Field surface matches the request
shapes consumed by backend.app.services.events.service + conversion.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class EventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    location: str | None = None


EventSplitType = Literal["equal", "custom", "percentage", "host_pays_all"]


class EventConvertRequest(BaseModel):
    paid_by_member_id: str
    title: str | None = None
    category: Literal["booking", "ministop", "coaching", "equipment", "other"]
    total_amount: int = Field(gt=0)
    split_type: EventSplitType
    line_item_description: str | None = None
    custom_amounts: dict[str, int] | None = None
    percentages: dict[str, int] | None = None
    notes: str | None = None
