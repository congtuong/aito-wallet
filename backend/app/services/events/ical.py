"""iCal (RFC-5545) feed builder + data access for tenant events.

The ``build_feed`` function is pure — no DB access. ``IcalFeedService``
owns the queries the router needs: load active events, fetch tenant by
share token, rotate token, read current token.
"""

from __future__ import annotations

import uuid
from datetime import timezone
from typing import Iterable

from icalendar import Calendar, Event as ICalEvent
from icalendar import vText
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.tenant import Tenant
from app.shared.time import now_utc


def build_feed(events: Iterable[Event], *, cal_name: str = "CourtPay Events") -> bytes:
    """Return an RFC-5545 VCALENDAR feed as bytes (UTF-8 + CRLF line endings)."""
    cal = Calendar()
    cal.add("prodid", "-//CourtPay//Events//EN")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")
    cal.add("x-wr-calname", vText(cal_name))

    for ev in events:
        ie = ICalEvent()
        ie.add("uid", f"{ev.id}@courtpay.local")
        ie.add("dtstamp", now_utc())
        ie.add("summary", ev.title)
        if ev.description:
            ie.add("description", ev.description)
        if ev.location:
            ie.add("location", ev.location)
        if ev.start_time is not None:
            ie.add("dtstart", ev.start_time.astimezone(timezone.utc))
        if ev.end_time is not None:
            ie.add("dtend", ev.end_time.astimezone(timezone.utc))
        ie.add("status", "CONFIRMED" if ev.status != "cancelled" else "CANCELLED")
        cal.add_component(ie)

    return cal.to_ical()


def ensure_share_token(token: uuid.UUID | str | None) -> str | None:
    """Normalize token to a string (uuid or pre-stringified)."""
    if token is None:
        return None
    if isinstance(token, str):
        return token
    return str(token)


class IcalFeedService:
    """Data access for the iCal feed endpoints."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_active_events(self, tenant_id: uuid.UUID) -> list[Event]:
        stmt = (
            select(Event)
            .where(
                Event.tenant_id == tenant_id,
                Event.status != "cancelled",
            )
            .order_by(Event.start_time.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_tenant_by_share_token(
        self, tenant_id: uuid.UUID, token: str | None
    ) -> Tenant | None:
        if not token:
            return None
        try:
            token_uuid = uuid.UUID(token)
        except ValueError:
            return None
        stmt = select(Tenant).where(
            Tenant.id == tenant_id,
            Tenant.share_token == token_uuid,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_tenant(self, tenant_id: uuid.UUID) -> Tenant | None:
        return await self.session.get(Tenant, tenant_id)

    async def rotate_share_token(self, tenant_id: uuid.UUID) -> Tenant | None:
        tenant = await self.session.get(Tenant, tenant_id)
        if tenant is None:
            return None
        tenant.share_token = uuid.uuid4()
        await self.session.flush()
        return tenant
