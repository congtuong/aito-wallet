"""Tenant model."""
import uuid
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, BaseMixin


class Tenant(Base, BaseMixin):
    """Represents a badminton court/tenant."""
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String)
    invite_code: Mapped[str] = mapped_column(String, unique=True, index=True)
    webhook_secret: Mapped[str | None] = mapped_column(String, nullable=True)
