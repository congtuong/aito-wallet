"""Per-user LLM configuration: provider model, connection config, secret blob.

The old table held one encrypted API key per provider and a user could have
several rows. The assistant now resolves exactly one active configuration, so
this migration keeps the newest row per user and enforces that invariant.

Revision ID: 043_user_llm_config
Revises: 042_payment_webhook_dedupe
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "043_user_llm_config"
down_revision = "042_payment_webhook_dedupe"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_api_keys", sa.Column("model", sa.Text(), nullable=True))
    op.add_column(
        "user_api_keys",
        sa.Column(
            "config",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "user_api_keys",
        sa.Column("encrypted_credentials", sa.Text(), nullable=True),
    )
    op.alter_column(
        "user_api_keys",
        "encrypted_key",
        existing_type=sa.Text(),
        nullable=True,
    )

    # Keep the newest row per user before enforcing one active configuration.
    op.execute(
        """
        DELETE FROM user_api_keys a
        USING user_api_keys b
        WHERE a.user_id = b.user_id
          AND (
            a.created_at < b.created_at
            OR (a.created_at = b.created_at AND a.id < b.id)
          )
        """
    )
    op.create_index(
        "uq_user_api_keys_user_id",
        "user_api_keys",
        ["user_id"],
        unique=True,
    )


def downgrade() -> None:
    # The pre-043 schema stores one encrypted API key per row and requires
    # it, so rows written by the new code (encrypted_key left NULL, secret in
    # encrypted_credentials) cannot be represented and would make the
    # NOT NULL change below fail *after* the index was already dropped.
    # Delete exactly those unrepresentable rows first, while the schema is
    # still intact, so a rollback always completes.
    op.execute("DELETE FROM user_api_keys WHERE encrypted_key IS NULL")
    op.drop_index("uq_user_api_keys_user_id", table_name="user_api_keys")
    op.alter_column(
        "user_api_keys",
        "encrypted_key",
        existing_type=sa.Text(),
        nullable=False,
    )
    op.drop_column("user_api_keys", "encrypted_credentials")
    op.drop_column("user_api_keys", "config")
    op.drop_column("user_api_keys", "model")
