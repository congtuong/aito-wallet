"""add agent skill-profile and session columns

Revision ID: 030_agent_profile_cols
Revises: 029_settlement_unique_pending_pair
Create Date: 2026-09-30

Replaces two startup-SQL backfills that previously lived in
`agents/app/main.py:lifespan`:

1. `user_skill_profiles.profile` (JSONB) + `user_skill_profiles.profile_version`
   (INTEGER) — owned by the cortexmem profile store. Added to the SQLAlchemy
   model after the table already existed in Postgres (created by
   `Base.metadata.create_all`), so live databases were missing them and the
   reflection code crashed with `UndefinedColumnError: column
   user_skill_profiles.profile does not exist`.

2. `agent_sessions.external_session_key` (TEXT) plus two supporting indexes
   (`uq_agent_sessions_external_session_scope` unique on
   (tenant_id, channel, external_session_key), and
   `ix_agent_sessions_external_session_key`). Used to link agno sessions
   back to a tenant-scoped channel-side conversation identifier.

Idempotent: column adds inspect INFORMATION_SCHEMA first; index creates use
`IF NOT EXISTS`. Safe to re-run on databases that were already backfilled
out-of-band or after a partial failure.
"""

import sys
from pathlib import Path
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# The introspection helpers are shared by every revision that has to check
# what a table already contains. They live next to the revisions, so the
# migrations directory has to be importable — alembic only puts the
# application package on the path, never this one.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from migration_helpers import existing_columns, existing_indexes  # noqa: E402


# revision identifiers, used by Alembic.
revision: str = "030_agent_profile_cols"  # pragma: allowlist secret
down_revision: Union[str, Sequence[str], None] = (
    "029_settlement_unique_pending_pair",  # pragma: allowlist secret
    "022_add_used_at",  # pragma: allowlist secret
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_USER_SKILL_TABLE = "user_skill_profiles"

_AGENT_SESSIONS_TABLE = "agent_sessions"
_AGENT_SESSIONS_COLUMNS: tuple[tuple[str, sa.types.TypeEngine], ...] = (
    ("external_session_key", sa.Text()),
)
_AGENT_SESSIONS_INDEXES: tuple[dict, ...] = (
    {
        "name": "uq_agent_sessions_external_session_scope",
        "columns": ["tenant_id", "channel", "external_session_key"],
        "unique": True,
    },
    {
        "name": "ix_agent_sessions_external_session_key",
        "columns": ["external_session_key"],
        "unique": False,
    },
)


def _table_row_count(table: str) -> int:
    bind = op.get_bind()
    # `table` is a module constant, never user input.
    return bind.execute(sa.text(f"SELECT count(*) FROM {table}")).scalar() or 0  # nosec B608


def upgrade() -> None:
    # --- user_skill_profiles: cortexmem A-Mem blob ---
    # The table was created by the agents service's `Base.metadata.create_all`
    # before the `profile`/`profile_version` columns existed. PG fast-default
    # on `JSONB NOT NULL DEFAULT '{}'::jsonb` orphans a TOAST OID in this
    # volume, so even a plain `ADD COLUMN profile JSONB` fails with
    # `UndefinedFileError`. The table is empty (verified before run), so the
    # safe path is DROP + CREATE with the full schema.
    existing = existing_columns(_USER_SKILL_TABLE)
    needs_recreate = not {"profile", "profile_version"}.issubset(existing)
    if needs_recreate:
        if _table_row_count(_USER_SKILL_TABLE) > 0:
            raise RuntimeError(
                "user_skill_profiles already contains rows; cannot recreate "
                "it to add the missing `profile`/`profile_version` columns "
                "without data loss. Backfill the columns manually first, "
                "then re-run this migration."
            )
        op.drop_table(_USER_SKILL_TABLE)
        op.create_table(
            _USER_SKILL_TABLE,
            sa.Column("user_id", sa.Uuid(), primary_key=True),
            sa.Column(
                "preferred_language",
                sa.String(2),
                nullable=False,
                server_default="vi",
            ),
            sa.Column("last_used_bank_config_id", sa.Uuid(), nullable=True),
            sa.Column(
                "auto_settle_after_close",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            ),
            sa.Column(
                "auto_settle_samples",
                sa.Integer(),
                nullable=False,
                server_default="0",
            ),
            sa.Column(
                "auto_settle_accepts",
                sa.Integer(),
                nullable=False,
                server_default="0",
            ),
            sa.Column(
                "qr_compact_mode",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
            sa.Column(
                "profile",
                sa.dialects.postgresql.JSONB(),
                nullable=False,
                server_default=sa.text("'{}'::jsonb"),
            ),
            sa.Column(
                "profile_version",
                sa.Integer(),
                nullable=False,
                server_default="1",
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(),
                server_default=sa.func.now(),
                nullable=False,
            ),
        )

    # --- agent_sessions: external session linkage (no-op if 014 already applied) ---
    existing = existing_columns(_AGENT_SESSIONS_TABLE)
    with op.batch_alter_table(_AGENT_SESSIONS_TABLE) as batch_op:
        for name, column_type in _AGENT_SESSIONS_COLUMNS:
            if name in existing:
                continue
            batch_op.add_column(sa.Column(name, column_type, nullable=True))

    existing_idx = existing_indexes(_AGENT_SESSIONS_TABLE)
    for spec in _AGENT_SESSIONS_INDEXES:
        if spec["name"] in existing_idx:
            continue
        op.create_index(
            spec["name"],
            _AGENT_SESSIONS_TABLE,
            spec["columns"],
            unique=spec["unique"],
            if_not_exists=True,
        )


def downgrade() -> None:
    for spec in reversed(_AGENT_SESSIONS_INDEXES):
        op.drop_index(spec["name"], table_name=_AGENT_SESSIONS_TABLE)

    with op.batch_alter_table(_AGENT_SESSIONS_TABLE) as batch_op:
        for name, _ in reversed(_AGENT_SESSIONS_COLUMNS):
            batch_op.drop_column(name)

    op.drop_table(_USER_SKILL_TABLE)
