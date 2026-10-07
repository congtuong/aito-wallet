---
phase: 01
title: Backend foundation — models, migration, schemas
depends_on: []
files_added:
  - backend/app/models/event.py
  - backend/app/schemas/event.py
  - backend/alembic/versions/xxxx_add_events_tables.py
files_edited:
  - backend/app/models/__init__.py
---

# Phase 01 — Backend foundation

## Goal

Add the two new tables (`events`, `event_votes`), a single Alembic migration, and the Pydantic schemas. No service code, no routers yet.

## File-by-file

### `backend/app/models/event.py` (NEW)

Two tables following the existing patterns in `backend/app/models/cash_out.py`:

```python
import uuid
from datetime import datetime
from sqlalchemy import (
    String, Text, ForeignKey, UniqueConstraint, Index, func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Event(Base):
    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_date: Mapped[datetime | None] = mapped_column(nullable=True)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_by_member_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenant_members.id"), nullable=False)
    host_paid_by_member_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenant_members.id"), nullable=True)
    cash_out_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("cash_outs.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    voting_closed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    converted_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_events_tenant_status", "tenant_id", "status"),
        Index("ix_events_tenant_date", "tenant_id", "event_date"),
    )


class EventVote(Base):
    __tablename__ = "event_votes"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    voter_member_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("tenant_members.id"), nullable=False)
    voter_kind: Mapped[str] = mapped_column(String(10), nullable=False)
    voter_name_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    voter_user_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    voted_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("event_id", "voter_member_id", name="uq_event_vote_event_member"),
        Index("ix_event_votes_event", "event_id"),
    )
```

### `backend/app/models/__init__.py` (EDIT)

Add:

```python
from app.models.event import Event, EventVote  # noqa: F401
```

(Confirm exact import style matches the surrounding file — the wildcard `from app.models import *` in `backend/app/main.py` re-exports everything, so the explicit imports may already be unnecessary; inspect first.)

### `backend/app/schemas/event.py` (NEW)

```python
import uuid
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field
from app.schemas.cash_out import CashOutCategory


class EventCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    event_date: datetime | None = None
    location: str | None = Field(None, max_length=200)


class EventUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    event_date: datetime | None = None
    location: str | None = Field(None, max_length=200)


class EventVoteResponse(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    voter_name_snapshot: str
    voter_kind: str
    voted_at: datetime


class EventListResponse(BaseModel):
    id: uuid.UUID
    title: str
    event_date: datetime | None
    location: str | None
    status: str
    vote_count: int
    is_joined: bool
    created_by_name: str
    created_at: datetime


class EventDetailResponse(EventListResponse):
    description: str | None = None
    voting_closed_at: datetime | None = None
    converted_at: datetime | None = None
    cash_out_id: uuid.UUID | None = None
    host_paid_by_member_id: uuid.UUID | None = None
    votes: list[EventVoteResponse] = []


class EventConvertRequest(BaseModel):
    paid_by_member_id: uuid.UUID
    title: str | None = None
    category: CashOutCategory = "other"
    total_amount: int = Field(..., ge=0)
    split_type: Literal["equal", "custom", "percentage", "host_pays_all"] = "equal"
    line_item_description: str = "Event expense"
    custom_amounts: dict[str, int] | None = None
    percentages: dict[str, int] | None = None
    notes: str | None = None


class EventConvertResponse(BaseModel):
    event: EventDetailResponse
    cash_out_id: uuid.UUID


class EventPublicView(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    event_date: datetime | None
    location: str | None
    status: str
    vote_count: int
    my_vote: EventVoteResponse | None
```

### `backend/alembic/versions/xxxx_add_events_tables.py` (NEW)

Run `cd backend && alembic revision --autogenerate -m "add events tables"` after models are wired. Review the generated revision; should produce `events` + `event_votes` tables with FKs + indexes matching the model definitions. Add a down revision that drops both tables in reverse order.

## Acceptance

- [ ] `cd backend && alembic upgrade head` applies the new revision cleanly
- [ ] `cd backend && alembic downgrade base` rolls back cleanly
- [ ] `cd backend && python -c "from app.models.event import Event, EventVote; print('ok')"` exits 0
- [ ] `cd backend && python -c "from app.schemas.event import EventCreate, EventConvertRequest; print('ok')"` exits 0
- [ ] `cd backend && ruff check app/models/event.py app/schemas/event.py` exits 0
