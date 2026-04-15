FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml ./
RUN uv sync --no-dev
RUN uv pip install fastmcp[cli]

COPY . .

EXPOSE 8002

# Run custom Starlette app with API key middleware
# The app mounts FastMCP's streamable-http at /mcp
# Use .venv python directly to avoid uv run re-syncing deps
CMD [".venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]
