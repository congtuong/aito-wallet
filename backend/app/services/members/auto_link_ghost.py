"""Hardened auto-link: ghost → user.

Extracted from members/service.py:191 in Phase 03 so it can be shared between
the synchronous register path and any future batch reconciliation worker.

Contract:
- Idempotent: a ghost already linked to `user_id` is skipped, and an
  audit row is not written.
- Transactional: callers must wrap in `async with db.begin()`; on failure
  the entire link batch is rolled back.
- Audited: every successful match writes a single `ghost.linked` row.
- Returns the count of ghosts linked.
"""
from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_member import TenantMember
from app.shared.activity import log_activity
from app.utils.phone import normalize_or_none


async def auto_link_ghost(
    db: AsyncSession,
    user_id: uuid.UUID,
    phone: str,
    user_name: str,
) -> int:
    """Link every ghost tenant_member matching *phone* to *user_id*.

    The call must execute inside a transaction owned by the caller
    (``async with db.begin(): ... auto_link_ghost(...)``). This module
    neither opens nor commits a transaction.

    Returns the number of ghosts linked.
    """
    normalized = normalize_or_none(phone)
    if normalized is None:
        return 0
    trimmed = phone.strip()
    phone_clauses = [TenantMember.phone == normalized]
    if trimmed and trimmed != normalized:
        phone_clauses.append(TenantMember.phone == trimmed)
    stmt = select(TenantMember).where(
        or_(*phone_clauses),
        TenantMember.user_id.is_(None),
    )
    result = await db.execute(stmt)
    ghosts = list(result.scalars().all())

    linked = 0
    for ghost in ghosts:
        ghost.user_id = user_id
        ghost.name = user_name
        await db.flush()
        await log_activity(
            session=db,
            tenant_id=ghost.tenant_id,
            member_id=user_id,
            action="ghost.linked",
            entity_type="user",
            entity_id=user_id,
            changes={
                "linked_to_user_id": str(user_id),
                "ghost_id": str(ghost.id),
            },
        )
        linked += 1
    return linked


__all__ = ["auto_link_ghost"]