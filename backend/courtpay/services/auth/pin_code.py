"""The email code that confirms a PIN change.

A PIN is six digits — a far weaker secret than a password, and it is
the credential that unlocks the group's shared link. So changing one
takes more than the current PIN: the member also confirms a code sent
to their account's email, the same proof the registration flow uses.

A member with no account (a ghost) has no email to confirm with, so
they keep the current-PIN rule — the PIN they already know is the proof
they have.

The code lives on the user's row, in the columns the registration code
uses: "the latest code sent to this account's email". Nothing else
writes there for a verified account, so the two flows cannot collide —
a user who never completed their registration has a placeholder
password hash and cannot sign in to reach this at all.
"""

from __future__ import annotations

import secrets
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.user import User
from courtpay.services.auth.verification_codes import _hash_code
from courtpay.shared.time import now_utc

#: How long a PIN-change code stays valid. Shorter than the registration
#: code's 15 minutes: it authorises one action, and the member is
#: standing in front of the form waiting for it.
CODE_TTL_MINUTES = 10


class PinCodeService:
    """Issues and checks the code that confirms a PIN change."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def send(self, user: User, *, name: str) -> str:
        """Issue a code for *user*, store it, and email it.

        Returns the plaintext code — the caller logs it in dev (the
        same marker the registration code uses) and never stores it.
        """
        code = f"{secrets.randbelow(1_000_000):06d}"
        user.email_verification_code_hash = _hash_code(code)
        user.email_verification_expires_at = now_utc() + timedelta(
            minutes=CODE_TTL_MINUTES
        )
        await self.db.flush()

        await self._dispatch(to_email=user.email, name=name, code=code)
        return code

    async def verify(self, user: User, code: str) -> bool:
        """True when *code* is the user's current, unexpired code.

        A wrong code, an expired code and a missing code are all the
        same answer — the caller refuses the change either way.
        """
        stored_hash = user.email_verification_code_hash
        expires_at = user.email_verification_expires_at
        if not stored_hash or not expires_at:
            return False
        if now_utc() > expires_at:
            return False
        return _hash_code(code) == stored_hash

    async def consume(self, user: User) -> None:
        """Clear the code — it authorised one change, not many."""
        user.email_verification_code_hash = None
        user.email_verification_expires_at = None
        await self.db.flush()

    async def _dispatch(self, *, to_email: str, name: str, code: str) -> None:
        """Send the code through the worker.

        SMTP is slow and a transient outage must not roll back the row
        write the code depends on, so the send is enqueued — the same
        ARQ job the registration code uses.
        """
        try:
            from courtpay.tasks.queue import ArqQueue

            queue = ArqQueue()
            await queue.enqueue(
                "send_verification_email_job",
                to_email=to_email,
                name=name,
                code=code,
            )
        except Exception:
            # Swallow — the broker must not poison the PIN path. The
            # member can ask for another code.
            pass
