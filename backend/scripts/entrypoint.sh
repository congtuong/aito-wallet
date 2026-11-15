#!/bin/bash
set -e

# uv sync is handled by uv run or build-time sync

# Run the database setup script
echo "Starting database setup..."
if [ "${SKIP_DB_SETUP:-0}" = "1" ]; then
  echo "SKIP_DB_SETUP=1 — backend already owns schema setup."
else
  uv run python scripts/setup_db.py
fi

# Execute the CMD passed to the container
echo "Starting application..."
exec "$@"
