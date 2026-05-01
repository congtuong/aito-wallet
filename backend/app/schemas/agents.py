import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class AgentSessionBase(BaseModel):
    title: Optional[str] = None
    channel: str = "web"


class AgentSessionCreate(AgentSessionBase):
    pass


class AgentSessionUpdate(BaseModel):
    title: Optional[str] = None
    messages: Optional[str] = None


class AgentSessionResponse(AgentSessionBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    member_id: uuid.UUID
    messages: Optional[str] = None
    updated_at: datetime

    class Config:
        from_attributes = True


class AgentSessionListResponse(BaseModel):
    items: List[AgentSessionResponse]
    total: int
