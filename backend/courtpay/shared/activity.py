import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.activity_log import ActivityLog


async def log_activity(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    changes: dict | None = None,
) -> ActivityLog:
    """
    Log an activity for a tenant member.

    Args:
        session: Database session
        tenant_id: Tenant UUID
        member_id: Member UUID who performed the action
        action: Action type (created, updated, deleted, verified, joined, left, etc.)
        entity_type: Type of entity (payment, cash_out, transfer, member, etc.)
        entity_id: UUID of the entity
        changes: Optional dictionary of changes made

    Returns:
        Created ActivityLog instance
    """
    activity = ActivityLog(
        tenant_id=tenant_id,
        member_id=member_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        changes=changes,
    )
    session.add(activity)
    await session.flush()
    return activity
