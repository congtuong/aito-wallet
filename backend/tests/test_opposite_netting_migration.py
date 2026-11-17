"""Verify migration 051 backfills existing opposite transfer pairs."""

from __future__ import annotations

import importlib.util
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import (
    CHAR,
    Column,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    text as sa_text,
)

_MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "versions"
    / "051_backfill_opposite_netting.py"
)
_spec = importlib.util.spec_from_file_location("_051_backfill_net", _MIGRATION)
_migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_migration)


@pytest.fixture
def engine():
    engine = create_engine("sqlite:///:memory:")
    md = MetaData()
    Table(
        "transfers",
        md,
        Column("id", CHAR(32), primary_key=True),
        Column("tenant_id", CHAR(32), nullable=False),
        Column("from_member_id", CHAR(32), nullable=True),
        Column("to_member_id", CHAR(32), nullable=True),
        Column("amount", Integer, nullable=False),
        Column("paid_amount", Integer, nullable=False, server_default="0"),
        Column("status", String(32), nullable=False),
        Column("description", Text, nullable=True),
        Column("created_at", DateTime, nullable=True),
        Column("completed_at", DateTime, nullable=True),
        Column("source", String(32), nullable=False, server_default="manual"),
        Column("settled_by_webhook_id", CHAR(32), nullable=True),
        Column("verified_by", CHAR(32), nullable=True),
    )
    Table(
        "settlement_batches",
        md,
        Column("id", CHAR(32), primary_key=True),
        Column("tenant_id", CHAR(32), nullable=False),
        Column("from_member_id", CHAR(32), nullable=True),
        Column("to_member_id", CHAR(32), nullable=True),
        Column("total_amount", Integer, nullable=False),
        Column("transfer_count", Integer, nullable=False),
        Column("paid_amount", Integer, nullable=False, server_default="0"),
        Column("status", String(32), nullable=False),
        Column("bank_config_id", CHAR(32), nullable=True),
        Column("created_by", CHAR(32), nullable=True),
        Column("created_at", DateTime, nullable=True),
    )
    Table(
        "settlement_batch_transfers",
        md,
        Column("settlement_batch_id", CHAR(32), primary_key=True),
        Column("transfer_id", CHAR(32), primary_key=True),
    )
    Table(
        "tenant_members",
        md,
        Column("id", CHAR(32), primary_key=True),
        Column("balance", Integer, nullable=False, server_default="0"),
    )
    md.create_all(engine)
    yield engine
    engine.dispose()


def _id():
    return uuid.uuid4().hex


def _transfer(
    conn,
    *,
    tenant,
    from_id,
    to_id,
    amount,
    when,
    status="pending",
    paid=0,
    source="manual",
):
    transfer_id = _id()
    conn.execute(
        sa_text(
            """
            INSERT INTO transfers
            (id, tenant_id, from_member_id, to_member_id, amount, paid_amount,
             status, description, created_at, completed_at, source)
            VALUES
            (:id, :tenant, :from_id, :to_id, :amount, :paid,
             :status, :description, :when, NULL, :source)
            """
        ),
        {
            "id": transfer_id,
            "tenant": tenant,
            "from_id": from_id,
            "to_id": to_id,
            "amount": amount,
            "paid": paid,
            "status": status,
            "description": "test transfer",
            "when": when,
            "source": source,
        },
    )
    return transfer_id


def _seed(conn):
    tenant = _id()
    a, b = _id(), _id()
    conn.execute(
        sa_text("INSERT INTO tenant_members (id, balance) VALUES (:id, 0)"),
        {"id": a},
    )
    conn.execute(
        sa_text("INSERT INTO tenant_members (id, balance) VALUES (:id, 0)"),
        {"id": b},
    )
    now = datetime(2026, 1, 1)
    t1 = _transfer(
        conn,
        tenant=tenant,
        from_id=a,
        to_id=b,
        amount=30_000,
        when=now,
    )
    t2 = _transfer(
        conn,
        tenant=tenant,
        from_id=a,
        to_id=b,
        amount=30_000,
        when=now + timedelta(seconds=1),
    )
    t3 = _transfer(
        conn,
        tenant=tenant,
        from_id=b,
        to_id=a,
        amount=20_000,
        when=now + timedelta(seconds=2),
    )
    return tenant, a, b, t1, t2, t3


def test_backfills_opposite_pairs_and_balances(engine):
    with engine.begin() as conn:
        tenant, a, b, t1, t2, t3 = _seed(conn)
        netted, skipped = _migration._net_pairs(conn)
        assert (netted, skipped) == (1, 0)

    with engine.connect() as conn:
        rows = {
            row.id: row
            for row in conn.execute(
                sa_text(
                    "SELECT id, status, amount, paid_amount FROM transfers "
                    "WHERE tenant_id = :tenant"
                ),
                {"tenant": tenant},
            )
        }
        assert rows[t1].status == "partially_paid"
        assert rows[t1].paid_amount == 20_000
        assert rows[t2].status == "pending"
        assert rows[t2].paid_amount == 0
        assert rows[t3].status == "completed"
        assert rows[t3].paid_amount == 20_000

        batch = conn.execute(
            sa_text(
                "SELECT total_amount, transfer_count, status "
                "FROM settlement_batches WHERE tenant_id = :tenant"
            ),
            {"tenant": tenant},
        ).one()
        assert batch.total_amount == 40_000
        assert batch.transfer_count == 2
        assert batch.status == "pending"

        balances = dict(
            conn.execute(
                sa_text("SELECT id, balance FROM tenant_members WHERE id IN (:a, :b)"),
                {"a": a, "b": b},
            ).all()
        )
        assert balances[a] == -40_000
        assert balances[b] == 40_000

        assert _migration._net_pairs(conn) == (0, 0)


def test_payment_provenance_leaves_pair_unchanged(engine):
    with engine.begin() as conn:
        tenant, a, b, t1, t2, t3 = _seed(conn)
        conn.execute(
            sa_text("UPDATE transfers SET verified_by = :member WHERE id = :id"),
            {"member": b, "id": t3},
        )
        netted, skipped = _migration._net_pairs(conn)
        assert (netted, skipped) == (0, 1)

    with engine.connect() as conn:
        rows = {
            row.id: row.status
            for row in conn.execute(
                sa_text("SELECT id, status FROM transfers WHERE tenant_id = :tenant"),
                {"tenant": tenant},
            )
        }
        assert rows[t1] == rows[t2] == rows[t3] == "pending"
        assert (
            conn.execute(
                sa_text(
                    "SELECT COUNT(*) FROM settlement_batches WHERE tenant_id = :tenant"
                ),
                {"tenant": tenant},
            ).scalar_one()
            == 0
        )


def test_orphan_receiver_does_not_break_other_pairs(engine):
    """A NULL receiver is ignored; the valid reciprocal pair still nets."""
    with engine.begin() as conn:
        tenant, a, b, t1, t2, t3 = _seed(conn)
        _transfer(
            conn,
            tenant=tenant,
            from_id=a,
            to_id=None,
            amount=10_000,
            when=datetime(2026, 1, 1),
        )

        netted, skipped = _migration._net_pairs(conn)
        assert (netted, skipped) == (1, 0)

    with engine.connect() as conn:
        orphan = conn.execute(
            sa_text(
                "SELECT status, paid_amount FROM transfers "
                "WHERE tenant_id = :tenant AND to_member_id IS NULL"
            ),
            {"tenant": tenant},
        ).one()
        assert orphan.status == "pending"
        assert orphan.paid_amount == 0
        valid_states = {
            row.id: row.status
            for row in conn.execute(
                sa_text(
                    "SELECT id, status FROM transfers "
                    "WHERE tenant_id = :tenant AND to_member_id IS NOT NULL"
                ),
                {"tenant": tenant},
            )
        }
        assert valid_states[t1] == "partially_paid"
        assert valid_states[t2] == "pending"
        assert valid_states[t3] == "completed"
