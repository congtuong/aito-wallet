"""add event_votes.vote_kind column

Revision ID: 031_event_vote_kind
Revises: 030_agent_profile_cols
Create Date: 2026-09-30

Adds a `vote_kind` column to `event_votes` so members can explicitly
RSVP 'no' (decline) instead of only being able to vote/retract (presence
was previously implicit). Defaults to 'yes' so existing rows read
backwards-compatibly as confirmed attendees.

Also adds an `ix_event_votes_event_kind` index for efficient grouping
when rendering the voter breakdown UI.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "031_event_vote_kind"  # pragma: allowlist secret
down_revision: Union[str, Sequence[str], None] = (
    "030_agent_profile_cols"  # pragma: allowlist secret
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_TABLE = "event_votes"
_COLUMN = "vote_kind"
_INDEX = "ix_event_votes_event_kind"


def _existing_columns(table: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {col["name"] for col in inspector.get_columns(table)}


def _existing_indexes(table: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {idx["name"] for idx in inspector.get_indexes(table)}


def upgrade() -> None:
    existing_cols = _existing_columns(_TABLE)
    if _COLUMN not in existing_cols:
        with op.batch_alter_table(_TABLE) as batch_op:
            batch_op.add_column(
                sa.Column(
                    _COLUMN,
                    sa.String(length=10),
                    nullable=False,
                    server_default="yes",
                )
            )

    existing_idx = _existing_indexes(_TABLE)
    if _INDEX not in existing_idx:
        op.create_index(
            _INDEX,
            _TABLE,
            ["event_id", _COLUMN],
            unique=False,
            if_not_exists=True,
        )


def downgrade() -> None:
    existing_idx = _existing_indexes(_TABLE)
    if _INDEX in existing_idx:
        op.drop_index(_INDEX, table_name=_TABLE)

    existing_cols = _existing_columns(_TABLE)
    if _COLUMN in existing_cols:
        with op.batch_alter_table(_TABLE) as batch_op:
            batch_op.drop_column(_COLUMN)
