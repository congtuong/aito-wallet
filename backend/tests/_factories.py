"""Test factories for the ghost deprecation.

Phase 1 removed ``TenantMember.user_id``'s nullability. Tests that build
``TenantMember`` rows directly (balance, settlement, event fixtures)
must still pass a ``user_id``. Most of them do not care about the user
account — they just need a real UUID on the column so the NOT NULL
constraint is satisfied and SQLite (no FK enforcement) accepts the row.

``make_member`` mints a random UUID per call. Use it instead of
constructing ``TenantMember(...)`` directly whenever the test does not
need a real ``User`` row in the database.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from courtpay.models.tenant_member import TenantMember


def make_member(
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID | None = None,
    name: str = "Test Member",
    phone: str | None = None,
    balance: int = 0,
    role: str = "member",
    joined_at: datetime | None = None,
    **kwargs,
) -> TenantMember:
    """Build a ``TenantMember`` with a valid ``user_id`` for tests.

    The random ``user_id`` is not backed by a real ``User`` row, which
    is acceptable in the SQLite test environment because FK enforcement
    is off. Production paths (which all set ``user_id`` explicitly) and
    the TDD regression test (``test_no_ghost.py``) are unaffected.
    """
    return TenantMember(
        tenant_id=tenant_id,
        user_id=user_id if user_id is not None else uuid.uuid4(),
        name=name,
        phone=phone,
        balance=balance,
        role=role,
        joined_at=joined_at or datetime.now(),
        **kwargs,
    )
