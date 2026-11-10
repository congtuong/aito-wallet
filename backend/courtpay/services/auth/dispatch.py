"""What happened to a verification-code request.

The register routes used to answer ``{"email_sent": true}`` no matter what
the service did. That is a lie in three distinct situations — the address
already has a verified account, the broker refused the job, or a resend had
nothing pending — and in all three the user waited on a code that could
never arrive.

The service now says which of those happened, and the route maps the answer
to a status the frontend can act on. A small enum keeps the vocabulary in
one place instead of threading booleans through the call chain.
"""

from __future__ import annotations

from enum import StrEnum


class CodeDispatchStatus(StrEnum):
    """Outcome of a verification-code request."""

    #: The code was written and the email job reached the broker.
    SENT = "sent"
    #: The address already has a verified account; nothing was written or sent.
    ALREADY_REGISTERED = "already_registered"
    #: Resend without a pending code (no send_code ever ran for this address).
    NOTHING_TO_SEND = "nothing_to_send"
    #: The code is written but the broker refused the job, so no email will follow.
    QUEUE_UNAVAILABLE = "queue_unavailable"

    @property
    def email_queued(self) -> bool:
        """True only when an email job is on its way."""
        return self is CodeDispatchStatus.SENT
