"""Add email verification columns + OAuth-ready auth_provider columns.

Phase 1 of the email-verification plan. Adds nullable columns to
``users``:

- ``email_verified_at`` — set on successful verify-code.
- ``email_verification_code_hash`` — sha256 hex of the 6-digit code.
- ``email_verification_expires_at`` — UTC timestamp; 15 minutes by default.
- ``auth_provider`` — "password" | "google" | "microsoft" | …; default
  "password" for legacy rows.
- ``provider_subject`` — provider-issued stable id (OAuth); NULL for
  password rows.

``password_hash`` becomes NULL-able so OAuth users with no password
can have a presence in ``users``. Existing rows are NOT modified —
they keep their password_hash and gain ``auth_provider="password"``
via the server default. They are treated as unverified going forward
(``email_verified_at`` backfilled to NULL implicitly by the additive
schema change), forcing a re-verify on next login.

Revision ID: 036
Revises: 035_drop_ghost_pathway
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "036_user_email_verification"
down_revision = "035_drop_ghost_pathway"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("password_hash", existing_nullable=False, nullable=True)
        batch_op.add_column(
            sa.Column(
                "email_verified_at",
                sa.DateTime(timezone=True),
                nullable=True,
            )
        )
        batch_op.add_column(
            sa.Column(
                "email_verification_code_hash",
                sa.String(length=64),
                nullable=True,
            )
        )
        batch_op.add_column(
            sa.Column(
                "email_verification_expires_at",
                sa.DateTime(timezone=True),
                nullable=True,
            )
        )
        batch_op.add_column(
            sa.Column(
                "auth_provider",
                sa.String(length=20),
                nullable=False,
                server_default="password",
            )
        )
        batch_op.add_column(
            sa.Column(
                "provider_subject",
                sa.String(length=255),
                nullable=True,
            )
        )
        batch_op.create_index(
            "ix_users_email_verified_at",
            ["email_verified_at"],
        )
        batch_op.create_unique_constraint(
            "uq_users_auth_provider_subject",
            ["auth_provider", "provider_subject"],
        )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("uq_users_auth_provider_subject", type_="unique")
        batch_op.drop_index("ix_users_email_verified_at")
        batch_op.drop_column("provider_subject")
        batch_op.drop_column("auth_provider")
        batch_op.drop_column("email_verification_expires_at")
        batch_op.drop_column("email_verification_code_hash")
        batch_op.drop_column("email_verified_at")
        # Restore NOT NULL. Will fail if any password-less OAuth rows
        # exist; operator should resolve before downgrade.
        batch_op.alter_column("password_hash", existing_nullable=True, nullable=False)
