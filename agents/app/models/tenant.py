import uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, BaseMixin

class Tenant(Base, BaseMixin):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(index=True)
    slug: Mapped[str | None] = mapped_column(index=True, unique=True)
