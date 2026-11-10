# backend/scripts

## Overview

Operational scripts run by hand or by the container entrypoint: bring the
database up from scratch, and seed a demo tenant with a ghost member. Both
are standalone `__main__` programs — they are not imported by the
application.

## Interface

### `setup_db.py`

- `wait_for_db(url, timeout=60) -> bool` — wait for the database to accept connections before running anything against it.
- `run_migrations(command="upgrade") -> None` — run `alembic -c alembic.ini <command> head` with `PYTHONPATH` set to the backend directory, so Alembic can find `courtpay`.
- `setup_base_tables(url)` — create all tables from the SQLAlchemy metadata.
- `_is_fresh_db(url) -> bool` — check whether the database is fresh (no `alembic_version` table).

### `seed_ghost_test.py`

- `seed()` — create or fetch the demo tenant, its default `BankConfig`, a ghost `TenantMember` with a PIN, and a pending `Transfer` of 50,000 VND, for manual testing of the ghost portal.

### `entrypoint.sh`

- The container entrypoint: runs `uv run python scripts/setup_db.py`, then `exec "$@"` to hand over to the container's command. Fails fast (`set -e`) if the database setup fails.

## Invariants

- **The scripts add the backend directory to `sys.path`** so they can
  import `courtpay.config` regardless of the working directory they are
  launched from.
- **`run_migrations` runs from the backend root** and sets `PYTHONPATH`
  explicitly; a failure exits the process with a non-zero status rather
  than continuing against an unmigrated schema.
- **`_is_fresh_db` decides between the two bring-up paths.** A database
  with no `alembic_version` table is created from the ORM metadata; an
  existing one is migrated with Alembic.
- **The seeded tenant id is fixed** (`9f7037cd-a18c-452c-81a9-4b809c3c196b`)
  so the seed is repeatable — re-running it reuses the same rows.
- **The seed is idempotent.** It checks for the tenant, the bank config, the
  member and the transfer before inserting, and updates the existing
  transfer's settlement method when it is already present.
- **The scripts are not part of the application.** Nothing under
  `courtpay/` imports them.

## Side Effects

- **Writes to the configured PostgreSQL database** — creates tables, applies
  migrations, and inserts the demo tenant, bank config and member.
- Shells out to the `alembic` CLI as a subprocess.
- Reads `settings.DATABASE_URL` from the environment / `.env`.
- The seed writes a ghost member's PIN hash — the plaintext PIN is chosen
  by the script for the local demo tenant only.

## Verification

- Run: `cd backend && uv run pytest`
