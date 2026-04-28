#!/bin/bash
set -e

# Ensure dependencies are synced (important when volume mounting overwrites build-time .venv)
echo "Syncing dependencies..."
uv sync

# Run the database setup script
echo "Starting database setup..."
uv run python scripts/setup_db.py

# Execute the CMD passed to the container
echo "Starting application..."
exec "$@"
