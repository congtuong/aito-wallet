"""ActivityLog model aligned with the backend schema."""

import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_mcp.models.base import Base, BaseMixin


class ActivityLog(Base, BaseMixin):
    __tablename__ = "activity_logs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    action: Mapped[str] = mapped_column(String)
    entity_type: Mapped[str] = mapped_column(String)
    entity_id: Mapped[uuid.UUID] = mapped_column()
    changes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
