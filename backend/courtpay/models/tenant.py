import uuid

from sqlalchemy import String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from courtpay.models.base import Base, BaseMixin


class Tenant(Base, BaseMixin):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String)
    invite_code: Mapped[str] = mapped_column(String, unique=True, index=True)
    invite_pin: Mapped[str | None] = mapped_column(String, nullable=True)
    share_token: Mapped[str | None] = mapped_column(
        UUID(as_uuid=True), unique=True, index=True, nullable=True
    )


def share_token_clauses(share_token: str) -> list:
    """Both forms of a share token, for a lookup that must match either.

    ``share_token`` is a UUID column. Postgres stores it as a native uuid
    (no dashes), while a SQLite store keeps the dashed string it was
    given. Comparing against the parsed UUID finds the first and
    comparing against the raw string finds the second — so both forms are
    tried, the same way a phone is matched against both its normalised and
    its raw form.
    """
    clauses = []
    try:
        clauses.append(Tenant.share_token == uuid.UUID(share_token))
    except (ValueError, AttributeError, TypeError):
        pass
    trimmed = share_token.strip()
    if trimmed:
        clauses.append(Tenant.share_token == trimmed)
    return clauses
