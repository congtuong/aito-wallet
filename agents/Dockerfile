FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY ./cortexmem ./cortexmem
RUN uv sync --no-dev

COPY ./courtpay_agents ./courtpay_agents
COPY ./scripts ./scripts
COPY ./scenarios ./scenarios

EXPOSE 8001

CMD [".venv/bin/python", "-m", "uvicorn", "courtpay_agents.main:app", "--host", "0.0.0.0", "--port", "8001"]
