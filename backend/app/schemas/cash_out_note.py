import uuid
from datetime import datetime

from pydantic import BaseModel


class NoteCreate(BaseModel):
    """Request schema for creating a note."""

    content: str
    attachment_url: str | None = None


class NoteResponse(BaseModel):
    """Response schema for a note."""

    id: uuid.UUID
    cash_out_id: uuid.UUID
    author_member_id: uuid.UUID
    content: str
    attachment_url: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
