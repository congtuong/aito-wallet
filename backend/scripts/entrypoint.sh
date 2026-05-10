#!/bin/bash
set -e

# uv sync is handled by uv run or build-time sync

# Run the database setup script
echo "Starting database setup..."
uv run python scripts/setup_db.py

# Execute the CMD passed to the container
echo "Starting application..."
exec "$@"
