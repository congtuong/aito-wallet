"""Phone E.164 enforcement.

Adds CHECK constraints to ``users.phone`` and ``tenant_members.phone`` so any
non-NULL value matches the canonical E.164 shape (``+`` followed by 8–15
digits). The ORM-level ``@validates`` already normalises through
``to_e164``; the constraint is defence-in-depth against raw SQL writes and
back-fills that bypass SQLAlchemy event hooks.

No data migration: per user note, no existing row violates the shape.

Revision ID: 034
Revises: 033
"""
from __future__ import annotations

from alembic import op

revision = "034_phone_e164_check"
down_revision = "033_notification_delivery_status"
branch_labels = None
depends_on = None


_PHONE_E164 = (
    "phone IS NULL OR phone ~ '^\\+[0-9]{8,15}$'"
)


def upgrade() -> None:
    op.execute(
        f"ALTER TABLE users ADD CONSTRAINT ck_users_phone_e164 "
        f"CHECK ({_PHONE_E164})"
    )
    op.execute(
        f"ALTER TABLE tenant_members ADD CONSTRAINT ck_tenant_members_phone_e164 "
        f"CHECK ({_PHONE_E164})"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_phone_e164")
    op.execute(
        "ALTER TABLE tenant_members DROP CONSTRAINT IF EXISTS "
        "ck_tenant_members_phone_e164"
    )