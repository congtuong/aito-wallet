"""Phase 09 — Activity log audit surface (post-ghost-deprecation).

Only the share-token-rotation path produces a real ``ActivityLog`` row:

- ``share_token.rotated`` -> admin share-token rotation

Audit rows are immutable: no PATCH/PUT/DELETE on the activity endpoint.
PIN events are gone with the ghost pathway.
"""
from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest
import pytest_asyncio
from fastapi.security import HTTPAuthorizationCredentials
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.middleware.register_rate_limit import limiter
from courtpay.models.activity_log import ActivityLog
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember


@pytest_asyncio.fixture(autouse=True)
async def _reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


@pytest.mark.asyncio
class TestShareTokenRotatedAudit:
    async def test_share_token_rotated_writes_audit(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        """Rotating the share token must write a ``share_token.rotated`` row."""
        from courtpay.main import app
        from courtpay.shared.dependencies import get_tenant_member, security

        async def _override_member():
            return admin_member

        async def _override_security():
            return HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")

        app.dependency_overrides[get_tenant_member] = _override_member
        app.dependency_overrides[security] = _override_security
        try:
            with patch("courtpay.shared.dependencies.verify_token") as mock_verify:
                mock_verify.return_value = {
                    "role": "user",
                    "sub": str(admin_member.user_id or uuid.uuid4()),
                }
                r = await client.post(
                    f"/api/tenants/{test_tenant.id}/share-token/rotate"
                )
            assert r.status_code == 200, r.text
        finally:
            app.dependency_overrides.pop(get_tenant_member, None)
            app.dependency_overrides.pop(security, None)

        rows = (
            await db_session.execute(
                select(ActivityLog).where(
                    ActivityLog.tenant_id == test_tenant.id,
                    ActivityLog.action == "share_token.rotated",
                )
            )
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].entity_id == test_tenant.id
        assert rows[0].changes is not None
        assert rows[0].changes.get("tenant_id") == str(test_tenant.id)


@pytest.mark.asyncio
class TestActivityLogImmutable:
    async def test_no_mutation_routes_on_activity(
        self,
    ):
        """The activity endpoints must be read-only — no PATCH/PUT/DELETE."""
        from courtpay.main import app

        forbidden = {"PATCH", "PUT", "DELETE"}
        seen: list[tuple[str, str]] = []
        for route in app.routes:
            path = getattr(route, "path", None)
            if not path:
                continue
            if "/activity" not in path:
                continue
            methods = getattr(route, "methods", set()) or set()
            for method in methods:
                if method.upper() in forbidden:
                    seen.append((method.upper(), path))

        assert seen == [], (
            "Activity routes must be immutable; found mutation methods: "
            f"{seen}"
        )


@pytest.mark.asyncio
class TestActorAttribution:
    """The audit trail must say *who* did it, not just what happened."""

    async def test_activity_feed_resolves_the_actor_name(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        """The feed carries ``member_name`` next to the actor's id."""
        from courtpay.main import app
        from courtpay.services.reporting.activity import router as _router  # noqa: F401
        from courtpay.shared.activity import log_activity
        from courtpay.shared.dependencies import get_admin_member

        await log_activity(
            db_session,
            test_tenant.id,
            admin_member.id,
            "created",
            "cash_out",
            uuid.uuid4(),
            {"title": "Court"},
        )
        await db_session.flush()

        async def _override_admin():
            return admin_member

        app.dependency_overrides[get_admin_member] = _override_admin
        try:
            response = await client.get(f"/api/activity/{test_tenant.id}")
            assert response.status_code == 200, response.text
        finally:
            app.dependency_overrides.pop(get_admin_member, None)

        item = response.json()["items"][0]
        assert item["member_id"] == str(admin_member.id)
        assert item["member_name"] == admin_member.name
        assert item["entity_type"] == "cash_out"
        assert item["changes"]["title"] == "Court"

    async def test_closing_a_cash_out_logs_the_closer_not_transfer_rows(
        self, db_session: AsyncSession
    ):
        """One ``closed`` row naming the approver; no per-transfer noise."""
        from courtpay.services.cash_outs.service import CashOutService

        tenant = Tenant(id=uuid.uuid4(), name="Club", invite_code="ACT1")
        db_session.add(tenant)
        await db_session.flush()
        payer = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Payer", balance=0)
        friend = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Friend", balance=0)
        db_session.add_all([payer, friend])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=payer.id,
            paid_by=payer.id,
            title="Court",
            category="booking",
            line_items_data=[
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 100_000,
                    "participant_ids": [payer.id, friend.id],
                }
            ],
        )
        await service.cast_vote(cash_out.id, payer.id, "approve")
        await service.cast_vote(cash_out.id, friend.id, "approve")

        rows = (
            await db_session.execute(
                select(ActivityLog).where(ActivityLog.tenant_id == tenant.id)
            )
        ).scalars().all()
        closed = [r for r in rows if r.action == "closed" and r.entity_type == "cash_out"]
        assert len(closed) == 1
        assert closed[0].member_id == friend.id  # the member whose vote closed it
        assert closed[0].entity_id == cash_out.id
        # The debts are implied by the close; they must not masquerade as
        # transfers the expense creator made by hand.
        assert [r for r in rows if r.entity_type == "transfer" and r.action == "created"] == []

    async def test_creating_a_settlement_is_logged_with_the_actor(
        self, db_session: AsyncSession
    ):
        from courtpay.services.settlements.service import SettlementService
        from courtpay.services.transfers.service import TransferService

        tenant = Tenant(id=uuid.uuid4(), name="Club", invite_code="ACT2")
        db_session.add(tenant)
        await db_session.flush()
        debtor = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Debtor", balance=0)
        creditor = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Creditor", balance=0)
        db_session.add_all([debtor, creditor])
        await db_session.flush()

        await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=debtor.id,
            to_id=creditor.id,
            amount=50_000,
            description="Loan",
            created_by=debtor.id,
            status="pending",
        )

        batch = await SettlementService(db_session).get_or_create_batch(
            tenant_id=tenant.id,
            from_member_id=debtor.id,
            to_member_id=creditor.id,
            created_by=debtor.id,
        )

        rows = (
            await db_session.execute(
                select(ActivityLog).where(
                    ActivityLog.tenant_id == tenant.id,
                    ActivityLog.entity_type == "settlement",
                )
            )
        ).scalars().all()
        assert len(rows) == 1
        assert rows[0].action == "created"
        assert rows[0].member_id == debtor.id
        assert rows[0].entity_id == batch.id
        assert rows[0].changes["amount"] == 50_000


@pytest.mark.asyncio
class TestAdminActorAttribution:
    """An admin acting on someone's record must be the logged actor."""

    @staticmethod
    async def _club(db_session: AsyncSession, code: str):
        tenant = Tenant(id=uuid.uuid4(), name="Club", invite_code=code)
        db_session.add(tenant)
        await db_session.flush()
        creator = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Creator", balance=0)
        admin = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Admin", role="admin", balance=0
        )
        player = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Player", balance=0)
        db_session.add_all([creator, admin, player])
        await db_session.flush()
        return tenant, creator, admin, player

    @staticmethod
    async def _activity(db_session: AsyncSession, tenant_id, action: str, entity: str):
        rows = (
            await db_session.execute(
                select(ActivityLog).where(
                    ActivityLog.tenant_id == tenant_id,
                    ActivityLog.action == action,
                    ActivityLog.entity_type == entity,
                )
            )
        ).scalars().all()
        return rows

    async def test_editing_someone_elses_expense_logs_the_editor(
        self, db_session: AsyncSession
    ):
        from courtpay.services.cash_outs.service import CashOutService

        tenant, creator, admin, player = await self._club(db_session, "ACT10")
        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=creator.id,
            paid_by=creator.id,
            title="Court",
            category="booking",
            line_items_data=[
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 100_000,
                    "participant_ids": [creator.id, player.id],
                }
            ],
        )

        await service.update(cash_out.id, actor_member_id=admin.id, title="Court (fixed)")

        rows = await self._activity(db_session, tenant.id, "updated", "cash_out")
        assert len(rows) == 1
        assert rows[0].member_id == admin.id  # the editor, not the creator
        assert rows[0].entity_id == cash_out.id
        assert rows[0].changes["fields"] == ["title"]

        # Saving the form without changing anything must not add a row.
        await service.update(cash_out.id, actor_member_id=admin.id, title="Court (fixed)")
        rows = await self._activity(db_session, tenant.id, "updated", "cash_out")
        assert len(rows) == 1

    async def test_handing_over_an_expense_logs_the_requester(
        self, db_session: AsyncSession
    ):
        from courtpay.services.cash_outs.service import CashOutService

        tenant, creator, admin, player = await self._club(db_session, "ACT11")
        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=creator.id,
            paid_by=creator.id,
            title="Court",
            category="booking",
            line_items_data=[
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 100_000,
                    "participant_ids": [creator.id, player.id],
                }
            ],
        )

        await service.transfer_ownership(cash_out.id, admin.id, player.id)

        rows = await self._activity(db_session, tenant.id, "transferred", "cash_out")
        assert len(rows) == 1
        assert rows[0].member_id == admin.id
        assert rows[0].changes == {
            "from_member_id": str(creator.id),
            "to_member_id": str(player.id),
        }

    async def test_deleting_someone_elses_expense_logs_the_deleter(
        self, db_session: AsyncSession
    ):
        from courtpay.services.cash_outs.service import CashOutService

        tenant, creator, admin, player = await self._club(db_session, "ACT12")
        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=creator.id,
            paid_by=creator.id,
            title="Scratch",
            category="other",
            line_items_data=[
                {"description": "x", "quantity": 1, "unit_price": 1000,
                 "participant_ids": [creator.id, player.id]}
            ],
        )

        await service.delete(cash_out.id, admin.id)

        rows = await self._activity(db_session, tenant.id, "deleted", "cash_out")
        assert len(rows) == 1
        assert rows[0].member_id == admin.id

    async def test_deleting_a_transfer_logs_the_admin_not_the_creditor(
        self, db_session: AsyncSession
    ):
        from courtpay.services.transfers.service import TransferService

        tenant, creator, admin, player = await self._club(db_session, "ACT13")
        service = TransferService(db_session)
        transfer = await service.create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=player.id,
            to_id=creator.id,
            amount=20_000,
            description="Loan",
            created_by=player.id,
            status="pending",
        )

        await service.delete(tenant.id, transfer.id, actor_member_id=admin.id)

        rows = await self._activity(db_session, tenant.id, "deleted", "transfer")
        assert len(rows) == 1
        assert rows[0].member_id == admin.id  # not the creditor (creator)
        assert rows[0].member_id != creator.id

    async def test_recording_cash_for_a_member_logs_the_admin(
        self, db_session: AsyncSession
    ):
        from courtpay.services.payments.sepay import SePayParser
        from courtpay.services.payments.service import PaymentService
        from courtpay.services.transfers.service import TransferService

        tenant, creator, admin, player = await self._club(db_session, "ACT14")
        payment_service = PaymentService(db_session, SePayParser())

        assert creator.id != player.id and admin.id != player.id
        # Cash is only recorded against invoice debt, so close an invoice first;
        # the admin records the cash on the payer's behalf.
        from tests.conftest import create_closed_invoice

        await create_closed_invoice(
            db_session,
            tenant_id=tenant.id,
            paid_by_id=creator.id,
            debtor_id=player.id,
            total_amount=200_000,  # the player's share is 100_000
        )
        await payment_service.record_manual(
            tenant.id, player.id, 100_000, "cash", created_by=admin.id
        )

        rows = await self._activity(db_session, tenant.id, "completed", "payment")
        assert len(rows) == 1
        assert rows[0].member_id == admin.id
        assert rows[0].changes["member_id"] == str(player.id)
