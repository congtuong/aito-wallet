# backend/migrations

## Overview

The Alembic migration environment for the backend. `env.py` wires Alembic to
the application's `Base.metadata` and to the settings-driven database URL;
`migration_helpers.py` holds the schema-introspection helpers that the
revision scripts share; `versions/` holds the numbered revision scripts.

## Interface

### `env.py`

- `get_url()` — return `settings.DATABASE_URL`, so the migration and the
  application always target the same database.
- `run_migrations_offline()` — emit the SQL for the migrations without
  creating an Engine or a DBAPI connection.
- `run_migrations_online()` — create an async engine and run the migrations
  against a live connection.
- `do_run_migrations(connection)` — run the migrations on the given
  connection.
- `run_async_migrations()` — the async entry point used by the online path.
- `target_metadata` — `Base.metadata`, so `alembic revision --autogenerate`
  diffs against the real models.

### `migration_helpers.py`

- `existing_columns(table) -> set[str]` — the names of the columns *table*
  already has in the live database.
- `existing_indexes(table) -> set[str]` — the names of the indexes *table*
  already has in the live database.

### `versions/`

- The numbered revision scripts, each with an `upgrade()` and a
  `downgrade()` function. The current head reaches revision `051_backfill_opposite_netting`.
- `script.py.mako` — the template Alembic uses when a new revision file is
  scaffolded.

## Invariants

- **The migration URL is the application URL.** `get_url()` reads
  `settings.DATABASE_URL`; the migration never points at a different
  database than the app.
- **New revisions that add a column or an index must ask the database
  what is already there** — via `existing_columns` /
  `existing_indexes` (as `030` does) or an explicit `information_schema`
  check (as `011` does) — because the app also creates tables with
  `Base.metadata.create_all` and a migration can meet a schema that is
  already partly up to date. The shared helpers live in
  `migration_helpers.py`; a revision must put the migrations directory on
  `sys.path` to import them. Note that the existing chain is not
  uniformly idempotent: `011`, `030` and `034` guard themselves, while
  the older revisions (`013`, `015`, `018`, `019`, `020`, `025`, `027`,
  `033`, `036`, `037`, `038`) use bare `op.add_column` /
  `op.create_index` and would fail on a re-run against a
  partially-migrated schema.
- **`op.get_bind()` is only valid inside a migration.** The introspection
  helpers are meant to be called from `upgrade()` / `downgrade()`.
- **Every revision has a working `downgrade()`.**
- **The revision chain is not linear, and the filename prefix is not the
  apply order.** `014`, `016`, `022` and `030` are merge revisions with
  two parents, and `020` branches off `029`. `down_revision` is the
  authoritative ordering (see `versions/EGM.md`); a new revision is
  appended with the next number and declares its parent.

## Side Effects

- `run_migrations_online()` opens an async connection to the configured
  PostgreSQL database and applies the DDL.
- `run_migrations_offline()` writes the SQL statements to stdout.
- `existing_columns` / `existing_indexes` run an inspector query against
  the live database.
- Most migrations only touch schema. Data migrations (for example
  `048_aggregate_pending_transfers`, `050_reconcile_net_settlements` and
  `051_backfill_opposite_netting`)
  normalize existing rows in the same transaction and must be reviewed with
  the data shape they consume.

## Verification

- Run: `cd backend && uv run pytest`
- Apply the migrations: `cd backend && uv run alembic upgrade head`
