"""Verify migration 034_phone_e164_check cleans legacy data.

Pre-existing rows in production had raw VN numbers (``0XXXXXXXXX``) from
before the @validates layer landed. The migration's ``_normalize_table``
helper runs every non-NULL phone through ``to_e164`` so the new CHECK
constraint doesn't fire on application.

The CHECK itself is Postgres-only (no ``pg_constraint`` catalog in SQLite);
this test exercises the Python data step against an in-memory engine that
mirrors the production column types.

Alembic's online mode hands ``op.get_bind()`` a **synchronous** connection
(via ``run_sync`` in ``env.py``), so ``_normalize_table`` uses sync APIs.
The fixture below matches that contract.
"""
from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path

import pytest
from sqlalchemy import (
    CHAR,
    Column,
    MetaData,
    String,
    Table,
    create_engine,
    insert,
    select,
    text as sa_text,
)

# Load the migration by path — ``migrations.versions`` isn't an
# importable package, so ``import migrations.versions`` fails.
_MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "versions"
    / "034_phone_e164_check.py"
)
_spec = importlib.util.spec_from_file_location("_034_phone_e164_check", _MIGRATION)
_migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_migration)
_m034 = _migration


@pytest.fixture
def users_table_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    md = MetaData()
    Table(
        "users",
        md,
        Column("id", CHAR(32), primary_key=True),
        Column("phone", String(32), nullable=True),
    )
    md.create_all(engine)
    yield engine
    engine.dispose()


def _id_hex() -> str:
    return uuid.uuid4().hex


class TestNormalizeTable:
    def test_clean_e164_unchanged(self, users_table_engine):
        with users_table_engine.begin() as conn:
            conn.execute(
                sa_text("INSERT INTO users (id, phone) VALUES (:id, :phone)"),
                {"id": _id_hex(), "phone": "+84912345678"},
            )

        with users_table_engine.begin() as conn:
            count = _m034._normalize_table(conn, "users")

        assert count == 0

        with users_table_engine.connect() as conn:
            row = conn.execute(sa_text("SELECT phone FROM users")).first()
            assert row.phone == "+84912345678"

    def test_raw_vn_normalized_to_e164(self, users_table_engine):
        with users_table_engine.begin() as conn:
            conn.execute(
                sa_text("INSERT INTO users (id, phone) VALUES (:id, :phone)"),
                {"id": _id_hex(), "phone": "0912345678"},
            )

        with users_table_engine.begin() as conn:
            count = _m034._normalize_table(conn, "users")

        assert count == 1

        with users_table_engine.connect() as conn:
            row = conn.execute(sa_text("SELECT phone FROM users")).first()
            assert row.phone == "+84912345678"

    def test_unparseable_becomes_null(self, users_table_engine):
        with users_table_engine.begin() as conn:
            conn.execute(
                sa_text("INSERT INTO users (id, phone) VALUES (:id, :phone)"),
                {"id": _id_hex(), "phone": "garbage"},
            )

        with users_table_engine.begin() as conn:
            count = _m034._normalize_table(conn, "users")

        assert count == 1

        with users_table_engine.connect() as conn:
            row = conn.execute(sa_text("SELECT phone FROM users")).first()
            assert row.phone is None

    def test_null_passes_through(self, users_table_engine):
        with users_table_engine.begin() as conn:
            conn.execute(
                sa_text("INSERT INTO users (id, phone) VALUES (:id, :phone)"),
                {"id": _id_hex(), "phone": None},
            )

        with users_table_engine.begin() as conn:
            count = _m034._normalize_table(conn, "users")

        assert count == 0

    def test_mixed_batch(self, users_table_engine):
        rows_in = [
            "+84912345678",  # clean
            "0912345678",    # raw → normalize
            "garbage",       # invalid → NULL
            None,            # NULL stays
            "0987654321",    # raw → normalize
        ]
        with users_table_engine.begin() as conn:
            for phone in rows_in:
                conn.execute(
                    sa_text("INSERT INTO users (id, phone) VALUES (:id, :phone)"),
                    {"id": _id_hex(), "phone": phone},
                )

        with users_table_engine.begin() as conn:
            count = _m034._normalize_table(conn, "users")

        assert count == 3  # two raw + one garbage

        with users_table_engine.connect() as conn:
            result = conn.execute(
                sa_text("SELECT phone FROM users ORDER BY id")
            ).all()
            phones = [r.phone for r in result]
        assert sorted(p for p in phones if p) == ["+84912345678", "+84912345678", "+84987654321"]
        assert sum(1 for p in phones if p is None) == 2
