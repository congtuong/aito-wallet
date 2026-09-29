"""add external session key to agent sessions

Revision ID: 014_agent_session_external_key
Revises: 024_add_telegram_link_tokens_table, 013_add_password_reset_tokens
Create Date: 2026-05-24 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "014_agent_session_external_key"
down_revision: Union[str, Sequence[str], None] = (
    "024_add_telegram_link_tokens_table",
    "013_add_password_reset_tokens",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)

    columns = {column["name"] for column in inspector.get_columns("agent_sessions")}
    if "external_session_key" not in columns:
        op.add_column(
            "agent_sessions",
            sa.Column("external_session_key", sa.Text(), nullable=True),
        )

    indexes = {index["name"] for index in inspector.get_indexes("agent_sessions")}
    index_name = op.f("ix_agent_sessions_external_session_key")
    if index_name not in indexes:
        op.create_index(
            index_name,
            "agent_sessions",
            ["external_session_key"],
            unique=False,
        )

    unique_constraints = {
        constraint["name"]
        for constraint in inspector.get_unique_constraints("agent_sessions")
    }
    if "uq_agent_sessions_external_session_scope" not in unique_constraints:
        op.create_unique_constraint(
            "uq_agent_sessions_external_session_scope",
            "agent_sessions",
            ["tenant_id", "channel", "external_session_key"],
        )


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)

    unique_constraints = {
        constraint["name"]
        for constraint in inspector.get_unique_constraints("agent_sessions")
    }
    if "uq_agent_sessions_external_session_scope" in unique_constraints:
        op.drop_constraint(
            "uq_agent_sessions_external_session_scope",
            "agent_sessions",
            type_="unique",
        )

    indexes = {index["name"] for index in inspector.get_indexes("agent_sessions")}
    index_name = op.f("ix_agent_sessions_external_session_key")
    if index_name in indexes:
        op.drop_index(
            index_name,
            table_name="agent_sessions",
        )

    columns = {column["name"] for column in inspector.get_columns("agent_sessions")}
    if "external_session_key" in columns:
        op.drop_column("agent_sessions", "external_session_key")
