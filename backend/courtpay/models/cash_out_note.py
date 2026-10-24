import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from courtpay.models.base import Base, BaseMixin


class CashOutNote(Base, BaseMixin):
    """Notes/comments on cash outs."""

    __tablename__ = "cash_out_notes"

    cash_out_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cash_outs.id"), index=True
    )
    author_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), index=True, nullable=True
    )
    content: Mapped[str] = mapped_column(Text)
    attachment_url: Mapped[str | None] = mapped_column(String, nullable=True)
