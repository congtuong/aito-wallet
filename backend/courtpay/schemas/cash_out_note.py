import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class NoteCreate(BaseModel):
    """Request schema for creating a note."""

    content: str = Field(..., max_length=4000)
    attachment_url: str | None = Field(None, max_length=2048)


class NoteResponse(BaseModel):
    """Response schema for a note."""

    id: uuid.UUID
    cash_out_id: uuid.UUID
    author_member_id: uuid.UUID
    author_name: str | None = None
    content: str
    attachment_url: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
