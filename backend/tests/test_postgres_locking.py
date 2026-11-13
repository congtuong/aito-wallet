"""Lock-order tests that need real PostgreSQL.

SQLite has no advisory locks and its tests run serially, so it cannot show
that transfer-scope and batch-scope confirmations of the same pair do not
deadlock or double-pay. Point POSTGRES_TEST_URL at a disposable database that
scripts/setup_db.py has bootstrapped, and run the file without the SQLite
conftest:

    uv run pytest --noconftest tests/test_postgres_locking.py -q
"""

import asyncio
import os
import uuid
from datetime import datetime, timedelta

# This file runs against a real PostgreSQL with ``--noconftest``: the shared
# conftest rewrites UUID columns for SQLite and would break the native type.
#   python scripts/setup_db.py   (once, with DATABASE_URL set)
#   POSTGRES_TEST_URL=... pytest --noconftest tests/test_postgres_locking.py
os.environ.setdefault("DATABASE_URL", os.environ.get("POSTGRES_TEST_URL", "sqlite"))
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")
os.environ.setdefault("JWT_SECRET", "test-secret-for-testing-32-chars-min-aaaa")
os.environ.setdefault(
    "REFRESH_JWT_SECRET", "refresh-test-secret-for-testing-32-chars-min-aaaa"
)

import pytest
import pytest_asyncio
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from courtpay.models.settlement import SettlementBatch
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.settlements.service import SettlementService

PG_URL = os.environ.get("POSTGRES_TEST_URL")
pytestmark = pytest.mark.skipif(
    not PG_URL, reason="set POSTGRES_TEST_URL to run the PostgreSQL lock tests"
)


@pytest_asyncio.fixture
async def pg():
    """A bootstrapped database (``scripts/setup_db.py``), emptied per test."""
    engine = create_async_engine(PG_URL, pool_size=5, max_overflow=5)
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM notification_action_tokens"))
        await conn.execute(text("DELETE FROM cash_out_approvals"))
        await conn.execute(text("DELETE FROM cash_out_line_splits"))
        await conn.execute(text("DELETE FROM cash_out_line_items"))
        await conn.execute(text("DELETE FROM cash_outs"))
        await conn.execute(text("DELETE FROM activity_logs"))
        await conn.execute(text("DELETE FROM settlement_batch_transfers"))
        await conn.execute(text("DELETE FROM settlement_batches"))
        await conn.execute(text("DELETE FROM transfers"))
        await conn.execute(text("DELETE FROM notifications"))
        await conn.execute(text("DELETE FROM tenant_members"))
        await conn.execute(text("DELETE FROM tenants"))
    maker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield maker
    finally:
        await engine.dispose()


async def _seed(maker):
    async with maker() as db:
        tenant = Tenant(name="Lock", invite_code=f"lock-{uuid.uuid4().hex[:8]}")
        db.add(tenant)
        await db.flush()
        creditor = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Creditor",
            role="member", balance=0, joined_at=datetime.now(),
        )
        debtor = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Debtor",
            role="member", balance=0, joined_at=datetime.now(),
        )
        db.add_all([creditor, debtor])
        await db.flush()
        older = Transfer(
            id=uuid.uuid4(), tenant_id=tenant.id,
            from_member_id=debtor.id, to_member_id=creditor.id,
            amount=100_000, description="older", created_by=debtor.id,
            status="pending", settlement_method="manual", source="manual",
            created_at=datetime.now() - timedelta(minutes=30),
        )
        newer = Transfer(
            id=uuid.uuid4(), tenant_id=tenant.id,
            from_member_id=debtor.id, to_member_id=creditor.id,
            amount=30_000, description="newer", created_by=debtor.id,
            status="progressing", settlement_method="manual", source="manual",
            created_at=datetime.now() - timedelta(minutes=1),
        )
        db.add_all([older, newer])
        await db.flush()
        batch = await SettlementService(db).get_or_create_batch(
            tenant_id=tenant.id,
            from_member_id=debtor.id,
            to_member_id=creditor.id,
            created_by=debtor.id,
        )
        await db.commit()
        return tenant.id, creditor, debtor, older.id, newer.id, batch.id


async def _race(maker, *, transfer_delay: float, batch_delay: float):
    """Run both scopes on one pair and report the settled state."""
    tenant_id, creditor, debtor, older_id, newer_id, batch_id = await _seed(maker)

    async def confirm_transfer():
        await asyncio.sleep(transfer_delay)
        async with maker() as db:
            actor = await db.get(TenantMember, creditor.id)
            await SettlementService(db).confirm_receipt(actor, transfer_id=newer_id)
            await db.commit()

    async def confirm_batch():
        await asyncio.sleep(batch_delay)
        async with maker() as db:
            actor = await db.get(TenantMember, creditor.id)
            await SettlementService(db).confirm_receipt(actor, batch_id=batch_id)
            await db.commit()

    results = await asyncio.gather(
        confirm_transfer(), confirm_batch(), return_exceptions=True
    )
    errors = [r for r in results if isinstance(r, Exception)]

    async with maker() as db:
        older = await db.get(Transfer, older_id)
        newer = await db.get(Transfer, newer_id)
        credits = (
            await db.execute(
                select(func.count()).select_from(Transfer).where(
                    Transfer.tenant_id == tenant_id,
                    Transfer.from_member_id.is_(None),
                )
            )
        ).scalar_one()
        batch = await db.get(SettlementBatch, batch_id)
        await db.refresh(batch)
        return errors, older, newer, credits, batch


@pytest.mark.asyncio
async def test_transfer_first_then_batch_does_not_deadlock(pg):
    errors, older, newer, credits, batch = await _race(
        pg, transfer_delay=0.0, batch_delay=0.05
    )

    assert errors == [], f"deadlock/refusal: {errors}"
    assert (older.status, newer.status) == ("completed", "completed")
    assert (older.paid_amount, newer.paid_amount) == (100_000, 30_000)
    assert credits == 0
    assert batch.status == "paid"


@pytest.mark.asyncio
async def test_batch_first_then_transfer_does_not_double_pay(pg):
    errors, older, newer, credits, batch = await _race(
        pg, transfer_delay=0.05, batch_delay=0.0
    )

    assert errors == [], f"deadlock/refusal: {errors}"
    assert (older.status, newer.status) == ("completed", "completed")
    assert (older.paid_amount, newer.paid_amount) == (100_000, 30_000)
    assert credits == 0
    assert batch.status == "paid"


async def _pending_cash_out(maker):
    from courtpay.services.cash_outs.service import CashOutService
    from courtpay.models.notification import Notification
    from courtpay.models.notification_action_token import NotificationActionToken
    from courtpay.services.notifications.actions import tokens

    async with maker() as db:
        tenant = Tenant(name="Actions", invite_code=f"act-{uuid.uuid4().hex[:8]}")
        db.add(tenant)
        await db.flush()
        payer = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Payer", role="member",
            balance=0, joined_at=datetime.now(),
        )
        debtor = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Debtor", role="member",
            balance=0, joined_at=datetime.now(),
        )
        db.add_all([payer, debtor])
        await db.flush()
        cash_out = await CashOutService(db).create(
            tenant_id=tenant.id, created_by=payer.id, paid_by=payer.id,
            title="Race", category="court",
            line_items_data=[
                {
                    "description": "Court", "quantity": 1, "unit_price": 100_000,
                    "discount_amount": 0,
                    "participant_ids": [payer.id, debtor.id],
                }
            ],
        )
        notification = (
            await db.execute(
                select(Notification).where(
                    Notification.member_id == debtor.id,
                    Notification.type == "cash_out_approval",
                )
            )
        ).scalar_one()
        row = (
            await db.execute(
                select(NotificationActionToken).where(
                    NotificationActionToken.notification_id == notification.id,
                    NotificationActionToken.action == "approve",
                )
            )
        ).scalar_one()
        await db.commit()
        return tenant.id, debtor.id, cash_out.id, tokens.encode(row), row.id


@pytest.mark.asyncio
async def test_same_token_consumed_once_under_concurrency(pg):
    """Two clicks on one link: exactly one decision is recorded."""
    from courtpay.services.notifications.actions import executor

    tenant_id, debtor_id, cash_out_id, token, _row_id = await _pending_cash_out(pg)

    async def click():
        async with pg() as db:
            result = await executor.execute(db, token)
            await db.commit()
            return result

    results = await asyncio.gather(click(), click(), return_exceptions=True)
    ok = [r for r in results if isinstance(r, dict)]
    refused = [r for r in results if isinstance(r, Exception)]

    assert len(ok) == 1, results
    assert len(refused) == 1
    assert getattr(refused[0], "code", "") == "action_already_used"

    async with pg() as db:
        from courtpay.models.cash_out import CashOut

        cash_out = await db.get(CashOut, cash_out_id)
        await db.refresh(cash_out)
        assert cash_out.approvals_count == 1


@pytest.mark.asyncio
async def test_token_and_jwt_approve_do_not_deadlock(pg):
    """A link click and an in-app approval of the same row interleave safely."""
    from courtpay.models.cash_out import CashOut
    from courtpay.services.cash_outs.service import CashOutService
    from courtpay.services.notifications.actions import executor

    tenant_id, debtor_id, cash_out_id, token, _row_id = await _pending_cash_out(pg)

    async def via_token():
        async with pg() as db:
            await executor.execute(db, token)
            await db.commit()

    async def via_jwt():
        await asyncio.sleep(0.02)
        async with pg() as db:
            await CashOutService(db).cast_vote(cash_out_id, debtor_id, "approve")
            await db.commit()

    results = await asyncio.gather(via_token(), via_jwt(), return_exceptions=True)
    assert [r for r in results if isinstance(r, Exception)] == []

    async with pg() as db:
        cash_out = await db.get(CashOut, cash_out_id)
        await db.refresh(cash_out)
        assert cash_out.approvals_count == 1
