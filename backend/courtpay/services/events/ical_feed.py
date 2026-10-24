"""The iCal feed for a tenant's events.

``build_feed`` emits an RFC-5545 VCALENDAR with one VEVENT per event; the
``icalendar`` library does the escaping the RFC requires for commas,
semicolons and newlines in SUMMARY, DESCRIPTION and LOCATION.

``IcalFeedService`` owns the database side: looking the tenant up by its
public share token, listing the events that belong in the feed, and minting
a new share token.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from icalendar import Calendar, Event as IcalEvent
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.event import Event
from courtpay.models.tenant import Tenant


def _ical_event(event: Event, stamp: datetime) -> IcalEvent:
    """One VEVENT for one event."""
    ical_event = IcalEvent()
    ical_event.add("uid", f"{event.id}@courtpay.local")
    ical_event.add("summary", event.title)
    ical_event.add("dtstamp", stamp)
    if event.start_time:
        ical_event.add("dtstart", event.start_time)
    if event.end_time:
        ical_event.add("dtend", event.end_time)
    if event.location:
        ical_event.add("location", event.location)
    if event.description:
        ical_event.add("description", event.description)
    return ical_event


def build_feed(events: list[Event], cal_name: str = "CourtPay") -> bytes:
    """Emit the VCALENDAR body for ``events``.

    Cancelled events are excluded: they no longer happen.
    """
    calendar = Calendar()
    calendar.add("prodid", "-//CourtPay//iCal//EN")
    calendar.add("version", "2.0")
    calendar.add("x-wr-calname", cal_name)
    calendar.add("calscale", "GREGORIAN")

    stamp = datetime.now(timezone.utc)
    for event in events:
        if event.status == "cancelled":
            continue
        calendar.add_component(_ical_event(event, stamp))

    return calendar.to_ical()


class IcalFeedService:
    """Reads the events of a tenant and mints its share token."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_tenant_by_share_token(
        self, tenant_id: uuid.UUID, share_token: str
    ) -> Tenant | None:
        """The tenant, when the token is the one it publishes.

        A token that is not a UUID matches nothing: the caller turns that
        into the same 401 as a wrong token.
        """
        try:
            token_uuid = uuid.UUID(share_token)
        except (ValueError, AttributeError, TypeError):
            return None
        stmt = select(Tenant).where(
            Tenant.id == tenant_id,
            Tenant.share_token == token_uuid,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_tenant(self, tenant_id: uuid.UUID) -> Tenant | None:
        """The tenant, or None."""
        result = await self.session.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        return result.scalar_one_or_none()

    async def list_active_events(self, tenant_id: uuid.UUID) -> list[Event]:
        """The tenant's events that belong in the feed."""
        stmt = (
            select(Event)
            .where(Event.tenant_id == tenant_id)
            .order_by(Event.start_time.is_(None), Event.start_time)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def rotate_share_token(self, tenant_id: uuid.UUID) -> Tenant | None:
        """Mint a new share token; the old one stops working immediately."""
        tenant = await self.get_tenant(tenant_id)
        if tenant is None:
            return None
        tenant.share_token = uuid.uuid4()
        await self.session.flush()
        return tenant
