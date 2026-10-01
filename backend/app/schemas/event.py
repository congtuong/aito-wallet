"""Pydantic schemas for the events feature."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


CashOutCategory = Literal["booking", "ministop", "coaching", "equipment", "other"]


class EventCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    location: str | None = Field(None, max_length=200)


class EventUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    location: str | None = Field(None, max_length=200)


class EventVoteResponse(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    voter_member_id: uuid.UUID
    voter_name_snapshot: str
    voter_kind: str
    vote_kind: Literal["yes", "no"] = "yes"
    voted_at: datetime

    model_config = {"from_attributes": True}


class EventVoteRequest(BaseModel):
    """Body for POST /events/{id}/vote — explicit RSVP."""

    vote_kind: Literal["yes", "no"] = "yes"


class EventListResponse(BaseModel):
    id: uuid.UUID
    title: str
    start_time: datetime | None
    end_time: datetime | None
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
    start_time: datetime | None
    end_time: datetime | None
    location: str | None
    status: str
    vote_count: int
    my_vote: EventVoteResponse | None


class EventMemberRosterItem(BaseModel):
    """One row in the event-member roster.

    `vote_kind` is null when the member has not voted yet; otherwise it
    is the cast RSVP ("yes" attending, "no" declined). `voted_at` mirrors
    the same null semantics so the UI can render the "no response" bucket.
    """

    member_id: uuid.UUID
    name: str
    is_ghost: bool
    vote_kind: Literal["yes", "no"] | None = None
    voted_at: datetime | None = None


class EventMemberRosterResponse(BaseModel):
    event_id: uuid.UUID
    members: list[EventMemberRosterItem]
