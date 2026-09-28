"""iCal (RFC-5545) feed builder for tenant events.

Pure builder — no DB access. Caller is responsible for querying events
and stamping DTSTAMP/UID.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Iterable

from icalendar import Calendar, Event as ICalEvent
from icalendar import vText

from app.models.event import Event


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
        ie.add("dtstamp", datetime.now(timezone.utc))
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
