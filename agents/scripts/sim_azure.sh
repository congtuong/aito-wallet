#!/bin/bash
# Wrapper for simulate_user_cases with Azure provider + local DB.
# Source the project .env then override DATABASE_URL to localhost.
set -e
ROOT=/media/congtuong/D/personal/badminton_management
cd "$ROOT/agents"
set -a
. "$ROOT/.env"
set +a
export DATABASE_URL="postgresql+asyncpg://app:password@localhost:5433/badminton"
export MCP_URL="http://localhost:8002/mcp"
export MCP_API_KEY="dev-mcp-key-change-in-production"
export LLM_PROVIDER=azure
export LLM_MODEL="azure/gpt-5.6-luna"
exec "$ROOT/agents/.venv/bin/python" -m scripts.simulate_user_cases "$@"
