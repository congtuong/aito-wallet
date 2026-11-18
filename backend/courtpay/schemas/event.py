"""Pydantic schemas for the events feature."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from courtpay.schemas.cash_out import CashOutLineItemCreate
from courtpay.shared.money import MAX_VND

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
    vote_kind: Literal["yes", "no"] = "yes"
    voted_at: datetime

    model_config = {"from_attributes": True}


class EventVoteRequest(BaseModel):
    """Body for POST /events/{id}/vote — explicit RSVP."""

    vote_kind: Literal["yes", "no"] = "yes"


class EventMemberVoteRequest(BaseModel):
    """Body for POST /events/{id}/votes — the host records someone's RSVP."""

    member_id: uuid.UUID
    vote_kind: Literal["yes", "no"]


class EventNotifyResponse(BaseModel):
    """Result of POST /events/{id}/notify.

    Channel counts are what was actually queued for each transport, so
    ``notified: 3, email: 0`` explains itself: three members, none reachable
    by email (preference off, no address, or SMTP disabled).
    """

    notified: int
    in_app: int = 0
    telegram: int = 0
    email: int = 0


class EventListResponse(BaseModel):
    id: uuid.UUID
    title: str
    start_time: datetime | None
    end_time: datetime | None
    location: str | None
    status: str
    vote_count: int
    is_joined: bool
    created_by_member_id: uuid.UUID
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
    title: str | None = Field(None, max_length=200)
    category: CashOutCategory = "other"
    total_amount: int | None = Field(None, ge=0, le=MAX_VND)
    split_type: Literal["equal", "custom", "percentage", "host_pays_all"] = "equal"
    line_item_description: str = Field("Event expense", max_length=200)
    custom_amounts: dict[str, int] | None = None
    percentages: dict[str, int] | None = None
    notes: str | None = Field(None, max_length=4000)
    discount_amount: int = Field(0, ge=0, le=MAX_VND)
    # When present, the event sheet uses the same line-item editor as a
    # normal cash-out. The legacy single-line fields above stay supported for
    # older clients and for the simple equal-split flow.
    line_items: list[CashOutLineItemCreate] | None = Field(None, max_length=100)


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
    vote_kind: Literal["yes", "no"] | None = None
    voted_at: datetime | None = None


class EventMemberRosterResponse(BaseModel):
    event_id: uuid.UUID
    members: list[EventMemberRosterItem]
