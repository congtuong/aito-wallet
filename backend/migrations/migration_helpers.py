"""Introspection helpers shared by the Alembic revision scripts.

Several revisions add columns/indexes that may already exist on a live
database (the app creates tables with ``Base.metadata.create_all`` in
some environments, so a migration can run against a schema that is
already partially up to date). Those revisions have to ask the database
what is already there — the inspection helpers live here so the logic is
written once instead of copied into every revision.

``op.get_bind()`` is only valid while a migration runs, so these helpers
are meant to be called from ``upgrade()`` / ``downgrade()``.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


def existing_columns(table: str) -> set[str]:
    """Names of the columns *table* already has in the live database."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {col["name"] for col in inspector.get_columns(table)}


def existing_indexes(table: str) -> set[str]:
    """Names of the indexes *table* already has in the live database."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {idx["name"] for idx in inspector.get_indexes(table)}
