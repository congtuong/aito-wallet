"""Verify migration 050 reconciles only unambiguous legacy synthetic nets."""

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
    / "050_reconcile_net_settlements.py"
)
_spec = importlib.util.spec_from_file_location("_050_reconcile_net", _MIGRATION)
_migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_migration)


@pytest.fixture
def engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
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
    )
    Table(
        "settlement_batch_transfers",
        md,
        Column("settlement_batch_id", CHAR(32), primary_key=True),
        Column("transfer_id", CHAR(32), primary_key=True),
    )
    md.create_all(engine)
    yield engine
    engine.dispose()


def _id() -> str:
    return uuid.uuid4().hex


def _insert_transfer(
    conn,
    *,
    tenant_id,
    from_id,
    to_id,
    amount,
    status,
    description,
    created_at,
    paid_amount=0,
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
            (:id, :tenant_id, :from_id, :to_id, :amount, :paid_amount,
             :status, :description, :created_at, :completed_at, :source)
            """
        ),
        {
            "id": transfer_id,
            "tenant_id": tenant_id,
            "from_id": from_id,
            "to_id": to_id,
            "amount": amount,
            "paid_amount": paid_amount,
            "status": status,
            "description": description,
            "created_at": created_at,
            "completed_at": created_at if status == "completed" else None,
            "source": source,
        },
    )
    return transfer_id


def _seed_legacy(conn):
    tenant = _id()
    a, b = _id(), _id()
    now = datetime(2026, 1, 1, 12, 0, 0)
    t1 = _insert_transfer(
        conn,
        tenant_id=tenant,
        from_id=a,
        to_id=b,
        amount=30_000,
        status="completed",
        description="Settled by net settlement",
        created_at=now,
        paid_amount=30_000,
    )
    t2 = _insert_transfer(
        conn,
        tenant_id=tenant,
        from_id=a,
        to_id=b,
        amount=30_000,
        status="completed",
        description="Court 2 (settled by net settlement)",
        created_at=now + timedelta(seconds=1),
        paid_amount=30_000,
    )
    t3 = _insert_transfer(
        conn,
        tenant_id=tenant,
        from_id=b,
        to_id=a,
        amount=20_000,
        status="completed",
        description="Settled by net settlement",
        created_at=now + timedelta(seconds=2),
        paid_amount=20_000,
    )
    synthetic = _insert_transfer(
        conn,
        tenant_id=tenant,
        from_id=a,
        to_id=b,
        amount=40_000,
        status="pending",
        description="Net settlement",
        created_at=now + timedelta(seconds=3),
        source="net_settlement",
    )
    batch = _id()
    conn.execute(
        sa_text(
            """
            INSERT INTO settlement_batches
            (id, tenant_id, from_member_id, to_member_id, total_amount,
             transfer_count, paid_amount, status)
            VALUES (:id, :tenant, :from_id, :to_id, 40000, 1, 0, 'pending')
            """
        ),
        {"id": batch, "tenant": tenant, "from_id": a, "to_id": b},
    )
    conn.execute(
        sa_text(
            "INSERT INTO settlement_batch_transfers "
            "(settlement_batch_id, transfer_id) VALUES (:batch, :transfer)"
        ),
        {"batch": batch, "transfer": synthetic},
    )
    return tenant, a, b, t1, t2, t3, synthetic, batch


def test_legacy_synthetic_transfer_is_reconciled(engine):
    with engine.begin() as conn:
        tenant, a, b, t1, t2, t3, synthetic, batch = _seed_legacy(conn)
        groups = _migration._legacy_groups(conn)
        assert len(groups) == 1
        assert _migration._reconcile_one(conn, groups[0], groups[0].settlement_batch_id)

    with engine.connect() as conn:
        rows = {
            row.id: row
            for row in conn.execute(
                sa_text(
                    "SELECT id, status, amount, paid_amount, description "
                    "FROM transfers WHERE tenant_id = :tenant"
                ),
                {"tenant": tenant},
            )
        }
        assert rows[synthetic].status == "cancelled"
        assert rows[t1].status == "partially_paid"
        assert rows[t1].paid_amount == 20_000
        assert rows[t1].description is None
        assert rows[t2].status == "pending"
        assert rows[t2].paid_amount == 0
        assert rows[t3].status == "completed"
        assert rows[t3].paid_amount == 20_000
        assert rows[t3].description == "Offset by net settlement"

        batch_row = conn.execute(
            sa_text(
                "SELECT total_amount, transfer_count, status "
                "FROM settlement_batches WHERE id = :id"
            ),
            {"id": batch},
        ).one()
        assert batch_row.total_amount == 40_000
        assert batch_row.transfer_count == 2
        assert batch_row.status == "pending"

        links = (
            conn.execute(
                sa_text(
                    "SELECT transfer_id FROM settlement_batch_transfers "
                    "WHERE settlement_batch_id = :id ORDER BY transfer_id"
                ),
                {"id": batch},
            )
            .scalars()
            .all()
        )
        assert set(links) == {t1, t2}

        assert _migration._legacy_groups(conn) == []


def test_paid_original_history_leaves_the_group_untouched(engine):
    """The synthetic batch is unpaid, but an original had real money applied."""
    with engine.begin() as conn:
        tenant, a, b, t1, t2, t3, synthetic, batch = _seed_legacy(conn)
        paid_batch = _id()
        conn.execute(
            sa_text(
                """
                INSERT INTO settlement_batches
                (id, tenant_id, from_member_id, to_member_id, total_amount,
                 transfer_count, paid_amount, status)
                VALUES (:id, :tenant, :from_id, :to_id, 30000, 1, 10000, 'pending')
                """
            ),
            {"id": paid_batch, "tenant": tenant, "from_id": a, "to_id": b},
        )
        conn.execute(
            sa_text(
                "INSERT INTO settlement_batch_transfers "
                "(settlement_batch_id, transfer_id) VALUES (:batch, :transfer)"
            ),
            {"batch": paid_batch, "transfer": t2},
        )

        groups = _migration._legacy_groups(conn)
        assert len(groups) == 1
        assert not _migration._reconcile_one(
            conn, groups[0], groups[0].settlement_batch_id
        )

    with engine.connect() as conn:
        synthetic_row = conn.execute(
            sa_text("SELECT status FROM transfers WHERE id = :id"),
            {"id": synthetic},
        ).one()
        assert synthetic_row.status == "pending"
        t2_row = conn.execute(
            sa_text("SELECT status, paid_amount FROM transfers WHERE id = :id"),
            {"id": t2},
        ).one()
        assert t2_row.status == "completed"
        assert t2_row.paid_amount == 30_000
        batch_row = conn.execute(
            sa_text(
                "SELECT total_amount, transfer_count FROM settlement_batches "
                "WHERE id = :id"
            ),
            {"id": batch},
        ).one()
        assert batch_row.total_amount == 40_000
        assert batch_row.transfer_count == 1
