FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY ./cortexmem ./cortexmem
RUN uv sync --no-dev

COPY ./app ./app
COPY ./scripts ./scripts
COPY ./scenarios ./scenarios

EXPOSE 8001

CMD [".venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
