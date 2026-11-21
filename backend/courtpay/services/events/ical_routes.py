"""iCal feed endpoints — read-only public feed + admin token rotation."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.services.activity_log import write_activity
from courtpay.services.events.ical_feed import IcalFeedService, build_feed
from courtpay.shared.roles import is_staff
from courtpay.shared.dependencies import get_tenant_member


router = APIRouter(prefix="/api/tenants", tags=["ical"])


def _require_admin(member: TenantMember) -> None:
    if not is_staff(member.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can manage the share token",
        )


def _get_service(
    db: AsyncSession = Depends(get_db, scope="function"),
) -> IcalFeedService:
    return IcalFeedService(db)


@router.get("/{tenant_id}/events.ics")
async def get_events_feed(
    tenant_id: uuid.UUID,
    service: IcalFeedService = Depends(_get_service),
    token: str = Query(..., description="Per-tenant share token UUID"),
) -> Response:
    """Public RFC-5545 feed. Auth = `token` query param == tenant.share_token."""
    tenant = await service.get_tenant_by_share_token(tenant_id, token)
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing share token",
        )
    events = await service.list_active_events(tenant_id)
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
    service: IcalFeedService = Depends(_get_service),
) -> dict:
    """Return the tenant's share token. Admin only."""
    if member.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    _require_admin(member)
    tenant = await service.get_tenant(tenant_id)
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return {"share_token": str(tenant.share_token) if tenant.share_token else None}


@router.post("/{tenant_id}/share-token/rotate")
async def rotate_share_token(
    tenant_id: uuid.UUID,
    member: TenantMember = Depends(get_tenant_member),
    db: AsyncSession = Depends(get_db, scope="function"),
    service: IcalFeedService = Depends(_get_service),
) -> dict:
    """Mint a new share token. Admin only. Old token immediately invalid."""
    if member.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    _require_admin(member)
    tenant = await service.rotate_share_token(tenant_id)
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    await write_activity(
        db=db,
        tenant_id=tenant_id,
        actor_id=member.id,
        event="share_token.rotated",
        payload={"tenant_id": str(tenant_id)},
    )
    return {"share_token": str(tenant.share_token)}
