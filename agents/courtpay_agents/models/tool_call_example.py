"""ToolCallExample — a separate knowledge base of tool calls that worked.

Deliberately independent of the cortexmem memory (user profiles, Qdrant
engrams, learned lessons): this table answers one question only — "how was
this tool called successfully before?" — so a turn can be shown a few real
examples and stop guessing parameter names/shapes.

Both the arguments and the intent are de-identified on the way in: money →
0, names/free text → placeholder, enum-like literals kept, and the intent is
reduced to allowlisted feature words ("balance", "debt", ...) with no free
text at all — a member's name never reaches this table.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base
from courtpay_agents.models.user_skill_profile import _JsonSerializedDict


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ToolCallExample(Base):
    """One distinct (tool, argument shape) call that has succeeded."""

    __tablename__ = "tool_call_examples"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "tool_name",
            "arg_shape",
            name="uq_tool_call_examples_shape",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[str] = mapped_column(
        String(64), nullable=False, default="", index=True
    )
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # Sorted argument keys, e.g. "name" or "created_by_name,paid_by_name,title".
    # Two calls with the same shape collapse into one row with a higher count.
    arg_shape: Mapped[str] = mapped_column(String(255), nullable=False)
    # Masked arguments of the most recent call: structure + literal enums only.
    args_example: Mapped[dict] = mapped_column(
        _JsonSerializedDict(), nullable=False, default=dict
    )
    # Allowlisted intent features of the call (e.g. "balance debt"), never raw
    # user text: matching needs no embeddings and leaks no names or amounts.
    intent_features: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    success_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
