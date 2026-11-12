"""Regressions for the Postgres-only failures found in the first-run audit.

Three defects never showed up on SQLite:

* ``recurring_cash_outs.next_run`` was a naive column fed by an aware value,
  so creating a schedule (and the worker's due scan) raised on PostgreSQL;
* the Redis client had no socket timeout, so a stalled cache parked requests
  (and their pooled DB connections) until the pool ran out;
* pool exhaustion surfaced as a 500 instead of a 503.

These tests pin the contracts without needing a live database.
"""

import uuid

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as SATimeoutError
from starlette.requests import Request

from courtpay.config import settings
from courtpay.database import _engine_options
from courtpay.models.recurring_cash_out import RecurringCashOut
from courtpay.services.cache.service import RedisCacheService
from courtpay.services.recurring.service import RecurringService
from courtpay.shared.envelope import install_error_handlers
from fastapi import FastAPI


def _request() -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/tenants",
            "headers": [],
            "query_string": b"",
            "client": ("127.0.0.1", 1234),
            "server": ("test", 80),
            "scheme": "http",
        }
    )


def test_recurring_next_run_is_timezone_aware():
    """The schedule is computed from an aware "now"; the column must match."""
    assert RecurringCashOut.__table__.c.next_run.type.timezone is True


@pytest.mark.parametrize("pattern", ["weekly:tue", "monthly:1", "monthly:31"])
def test_next_run_is_aware_for_every_pattern(pattern: str):
    value = RecurringService.__new__(RecurringService)._calculate_next_run(pattern)
    assert value.tzinfo is not None, f"{pattern} produced a naive next_run"


def test_redis_client_bounds_every_round_trip():
    """A stalled cache must fail fast instead of holding the request."""
    client = RedisCacheService(host="127.0.0.1", port=56379)._get_client()
    kwargs = client.connection_pool.connection_kwargs
    assert kwargs["socket_timeout"] == settings.REDIS_SOCKET_TIMEOUT_SECONDS
    assert kwargs["socket_connect_timeout"] == settings.REDIS_SOCKET_TIMEOUT_SECONDS


def test_engine_options_configure_the_pool(monkeypatch):
    monkeypatch.setattr(
        settings, "DATABASE_URL", "postgresql+asyncpg://app:x@db:5432/badminton"
    )
    options = _engine_options()
    assert options["pool_pre_ping"] is True
    assert options["pool_size"] == settings.DB_POOL_SIZE
    assert options["max_overflow"] == settings.DB_MAX_OVERFLOW
    assert options["pool_timeout"] == settings.DB_POOL_TIMEOUT_SECONDS


def test_engine_options_leave_sqlite_alone(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    assert _engine_options() == {}


@pytest.mark.asyncio
async def test_pool_exhaustion_answers_503():
    app = FastAPI()
    install_error_handlers(app)
    handler = app.exception_handlers[SATimeoutError]

    response = await handler(_request(), SATimeoutError("QueuePool limit reached"))

    assert response.status_code == 503
    assert response.headers["retry-after"] == "2"
    body = response.body.decode()
    assert '"code":"database_busy"' in body.replace(" ", "")


@pytest.mark.asyncio
async def test_database_outage_answers_503():
    app = FastAPI()
    install_error_handlers(app)
    handler = app.exception_handlers[OperationalError]

    response = await handler(
        _request(), OperationalError("SELECT 1", {}, Exception("connection refused"))
    )

    assert response.status_code == 503
    assert '"code":"database_unavailable"' in response.body.decode().replace(" ", "")


def test_schema_invariants_cover_the_migration_only_objects():
    """A `create_all + stamp` bootstrap has to apply these explicitly."""
    from courtpay.schema_invariants import invariant_statements

    joined = "\n".join(invariant_statements())
    assert "uq_settlement_batches_pending_pair" in joined
    assert "trg_notifications_has_pending" in joined
    # Idempotent: a second run must not fail on the existing objects.
    assert "CREATE UNIQUE INDEX IF NOT EXISTS" in joined
    assert "DROP TRIGGER IF EXISTS" in joined


def test_invariants_are_stable_uuid_agnostic_sql():
    """Guard against accidental f-string/template drift in the DDL."""
    from courtpay.schema_invariants import invariant_statements

    for statement in invariant_statements():
        assert uuid.UUID(int=0).hex not in statement
        assert "{" not in statement
