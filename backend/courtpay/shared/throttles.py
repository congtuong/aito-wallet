"""Per-member write throttles for the endpoints that fan out to other people.

Creating an expense or a debt request notifies every participant — in the app,
on Telegram and by email. Nothing about that flow is expensive for the caller
and all of it is expensive for the recipients, so one member could flood a whole
club's chat and mailbox (and the provider bill) just by tapping "create".

These caps are generous for a real club (a person files a handful of expenses a
day) and stop the tap-tap-tap case. Like the registration limiter, the counter
is process-local: with several API replicas the effective cap multiplies, which
is a cost/abuse cap, not a security boundary.
"""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status

from courtpay.middleware.register_rate_limit import limiter


class WriteThrottle:
    """A sliding-window cap keyed by member id."""

    def __init__(self, action: str, limit: int, window_seconds: int) -> None:
        self.action = action
        self.limit = limit
        self.window_seconds = window_seconds

    def enforce(self, member_id: uuid.UUID) -> None:
        if not limiter.check(
            self.action, str(member_id), self.limit, self.window_seconds
        ):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="rate_limited",
                headers={"Retry-After": str(self.window_seconds)},
            )


#: 30 expenses an hour is already an unusual day; the point is to stop a loop.
CREATE_CASH_OUT = WriteThrottle("write_cash_out", 30, 3600)

#: Notes are cheap to read but still notify.
CREATE_NOTE = WriteThrottle("write_note", 120, 3600)
