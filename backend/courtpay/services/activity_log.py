"""Phase 09 — audit log writer for member/share-token events.

Thin wrapper over :mod:`app.shared.activity.log_activity` that keeps the
dot-notation event names stable (``pin.changed``, ``pin.reset``,
``share_token.rotated``) and the entity-mapping convention in one place.

The shared helper itself does not know about event taxonomy; this module
does. Callers should always go through :func:`write_activity` so the
``entity_type`` derivation stays consistent across services.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.shared.activity import log_activity


# Map of dot-notation event -> (entity_type, entity_id_key).
# The ``entity_id_key`` is the payload key whose value is used as the
# ActivityLog.entity_id FK target.
_EVENT_ENTITY: dict[str, tuple[str, str]] = {
    "pin.changed": ("member", "member_id"),
    "pin.reset": ("member", "member_id"),
    "share_token.rotated": ("tenant", "tenant_id"),
}


async def write_activity(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    event: str,
    payload: dict | None = None,
) -> None:
    """Write one audit row for *event*.

    The row is *appended* but not committed — the caller's session
    lifecycle owns the transaction, matching ``log_activity``.

    Args:
        db: Active async session.
        tenant_id: Owning tenant for the row.
        actor_id: Member UUID of the actor (may be None for system events).
        event: Dot-notation event name (e.g. ``pin.changed``).
        payload: Optional dict stored in ``changes`` JSONB. May contain
            the ``entity_id`` key when the event is not registered in
            :data:`_EVENT_ENTITY`.
    """
    payload = payload or {}
    entity_type, entity_id_key = _EVENT_ENTITY.get(event, ("audit", "entity_id"))
    entity_id = payload.get(entity_id_key) or payload.get("entity_id")
    if entity_id is None:
        raise ValueError(
            f"write_activity: payload for event {event!r} must include "
            f"a value for {entity_id_key!r}"
        )

    await log_activity(
        session=db,
        tenant_id=tenant_id,
        member_id=actor_id,
        action=event,
        entity_type=entity_type,
        entity_id=uuid.UUID(str(entity_id)),
        changes=payload,
    )


__all__ = ["write_activity"]
