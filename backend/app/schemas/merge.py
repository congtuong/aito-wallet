"""Schemas for member merge endpoint.

Three request/response shapes:
- MergePreview: counts + warnings returned by /merge-preview
- MergeRequest: body for /merge (absorbed_id + confirm flag)
- MergeResult: returned by /merge (audit_id + per-table reassign counts)
"""
from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class MergePreview(BaseModel):
    """Result of POST /merge-preview."""

    survivor_id: uuid.UUID
    absorbed_id: uuid.UUID
    absorbed_count: dict[str, int]
    balance_delta: int
    ghost_link_will_absorb: bool
    warnings: list[str] = Field(default_factory=list)


class MergeRequest(BaseModel):
    """Body for POST /merge."""

    absorbed_id: uuid.UUID
    confirm: bool = False


class MergeResult(BaseModel):
    """Result of POST /merge."""

    survivor_id: uuid.UUID
    absorbed_id: uuid.UUID
    reassigned: dict[str, int]
    audit_id: uuid.UUID


class RestoreResult(BaseModel):
    """Result of POST /merge-audit/{audit_id}/undo."""

    audit_id: uuid.UUID
    survivor_id: uuid.UUID
    absorbed_id: uuid.UUID
    restored_member_id: uuid.UUID
    fk_snapshot: dict[str, int]