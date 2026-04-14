"""Transfer model."""
import uuid
from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, BaseMixin


class Transfer(Base, BaseMixin):
    """Represents a money transfer between members."""
    __tablename__ = "transfers"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    from_member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    to_member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    amount: Mapped[int] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
