"""iCal feed endpoints — read-only public feed + admin token rotation."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.event import Event
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.services.activity_log import write_activity
from app.services.events.ical import build_feed
from app.shared.dependencies import get_tenant_member


router = APIRouter(prefix="/api/tenants", tags=["ical"])


async def _load_active_events(db: AsyncSession, tenant_id: uuid.UUID) -> list[Event]:
    stmt = (
        select(Event)
        .where(
            Event.tenant_id == tenant_id,
            Event.status != "cancelled",
        )
        .order_by(Event.start_time.asc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def _load_tenant_by_token(
    db: AsyncSession, tenant_id: uuid.UUID, token: str | None
) -> Tenant | None:
    if not token:
        return None
    try:
        token_uuid = uuid.UUID(token)
    except ValueError:
        return None
    stmt = select(Tenant).where(
        Tenant.id == tenant_id, Tenant.share_token == token_uuid
    )
    return (await db.execute(stmt)).scalar_one_or_none()


def _require_admin(member: TenantMember) -> None:
    if member.role not in {"owner", "admin", "tenant_admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can manage the share token",
        )


@router.get("/{tenant_id}/events.ics")
async def get_events_feed(
    tenant_id: uuid.UUID,
    token: str,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Public RFC-5545 feed. Auth = `token` query param == tenant.share_token."""
    tenant = await _load_tenant_by_token(db, tenant_id, token)
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing share token",
        )
    events = await _load_active_events(db, tenant_id)
    body = build_feed(events, cal_name=f"CourtPay · {tenant.name}")
    return Response(
        content=body,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": 'inline; filename="events.ics"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/{tenant_id}/share-token")
async def get_share_token(
    tenant_id: uuid.UUID,
    member: TenantMember = Depends(get_tenant_member),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return the tenant's share token. Admin only."""
    if member.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    _require_admin(member)
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    ).scalar_one_or_none()
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return {"share_token": str(tenant.share_token) if tenant.share_token else None}


@router.post("/{tenant_id}/share-token/rotate")
async def rotate_share_token(
    tenant_id: uuid.UUID,
    member: TenantMember = Depends(get_tenant_member),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Mint a new share token. Admin only. Old token immediately invalid."""
    if member.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    _require_admin(member)
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    ).scalar_one_or_none()
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    tenant.share_token = uuid.uuid4()
    await db.flush()
    await write_activity(
        db=db,
        tenant_id=tenant_id,
        actor_id=member.id,
        event="share_token.rotated",
        payload={"tenant_id": str(tenant_id)},
    )
    return {"share_token": str(tenant.share_token)}
