import uuid

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from courtpay_agents.models.base import Base, BaseMixin

class Tenant(Base, BaseMixin):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String)
    invite_code: Mapped[str] = mapped_column(String, unique=True, index=True)
    invite_pin: Mapped[str | None] = mapped_column(String, nullable=True)
    # The public share token of the tenant (the share portal and the PIN
    # login are gated on it).
    share_token: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
