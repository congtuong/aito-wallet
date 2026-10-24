"""Tenant model."""
import uuid
from sqlalchemy import String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column
from courtpay_mcp.models.base import Base, BaseMixin


class Tenant(Base, BaseMixin):
    """Represents a badminton court/tenant."""
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String)
    invite_code: Mapped[str] = mapped_column(String, unique=True, index=True)
    share_token: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), unique=True, index=True, nullable=True
    )
