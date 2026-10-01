"""Schemas for the anonymous QR-join endpoints."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, EmailStr, Field


class JoinPhoneCheckRequest(BaseModel):
    phone: str = Field(..., min_length=4, max_length=32)


class JoinGhostMatch(BaseModel):
    member_id: uuid.UUID
    name: str
    tenant_id: uuid.UUID
    tenant_name: str
    has_pin: bool
    is_linked: bool = False


class JoinPhoneCheckResponse(BaseModel):
    matches: list[JoinGhostMatch]


class JoinVerifyPinRequest(BaseModel):
    member_id: uuid.UUID
    pin: str = Field(..., min_length=6, max_length=6)


class JoinVerifyPinResponse(BaseModel):
    verified: bool


class JoinClaimRequest(BaseModel):
    member_id: uuid.UUID
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    name: str = Field(..., min_length=1, max_length=120)
    pin: str | None = Field(default=None, max_length=8)
