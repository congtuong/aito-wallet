"""Reintroduce ghost-member columns: nullable user_id, pin_hash,
pin_disabled_at, auth_version.

Reverses the schema half of 035_drop_ghost_pathway on tenant_members.
``event_votes.voter_kind`` deprecation is permanent — stay dropped.

Revision ID: 037_ghost_restore
Revises: 036_user_email_verification
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "037_ghost_restore"
down_revision = "036_user_email_verification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("tenant_members") as batch_op:
        batch_op.alter_column("user_id", existing_nullable=False, nullable=True)
        batch_op.add_column(sa.Column("pin_hash", sa.String, nullable=True))
        batch_op.add_column(
            sa.Column("pin_disabled_at", sa.DateTime, nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "auth_version",
                sa.Integer,
                nullable=False,
                server_default="0",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("tenant_members") as batch_op:
        batch_op.drop_column("auth_version")
        batch_op.drop_column("pin_disabled_at")
        batch_op.drop_column("pin_hash")
        batch_op.alter_column("user_id", existing_nullable=True, nullable=False)