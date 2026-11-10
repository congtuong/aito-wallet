"""Look a user up by email the way a person types it.

``EmailStr`` keeps the local part's case and only lower-cases the domain,
so ``TuongBCK@Gmail.com`` reaches the API unchanged while the stored row is
``tuongbck@gmail.com``. An exact-match query then misses: the register flow
inserts a second account for the same person, and login fails with the
"right" credentials.

Two mechanisms keep the notion of "the same email" stable:

- the ``User.email`` validator stores the canonical form (trimmed,
  lower-cased), so new rows never drift;
- this lookup compares case-insensitively, so rows written before that
  validator still match.
"""

from __future__ import annotations

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.user import User
from courtpay.utils.email import normalize_email


def _email_match(email: str) -> Select[tuple[User]]:
    """The canonical comparison query for one address.

    ``populate_existing`` is deliberate: an auth check must read the row as
    it is now, not the copy the surrounding session already has in memory
    (a verification that just committed would otherwise look stale).
    """
    return (
        select(User)
        .where(func.lower(User.email) == email)
        .execution_options(populate_existing=True)
    )


async def find_user_by_email(db: AsyncSession, email: str) -> User | None:
    """Return the user whose email matches *email*, ignoring case/whitespace."""
    canonical = normalize_email(email)
    if canonical is None:
        return None
    result = await db.execute(_email_match(canonical))
    return result.scalars().first()
