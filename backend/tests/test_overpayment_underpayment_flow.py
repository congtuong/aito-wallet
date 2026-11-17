"""End-to-end flow test for partial/over/under payments."""

import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy import select

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.services.debt_calculation.service import DebtCalculationService
from courtpay.services.members.balance import credit, recalculate, remaining_debt
from courtpay.services.payments.sepay import SePayParser
from courtpay.services.payments.service import PaymentService
from courtpay.services.settlements.service import SettlementService
from courtpay.services.transfers.service import TransferService


@pytest_asyncio.fixture
async def flow_tenant(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Flow Tenant", invite_code="FLOW01")
    db_session.add(tenant)
    await db_session.flush()
    return tenant


@pytest_asyncio.fixture
async def flow_members(db_session, flow_tenant):
    debtor = TenantMember(
        id=uuid.uuid4(),
        tenant_id=flow_tenant.id,
        name="Debtor",
        balance=0,
        role="member",
    )
    creditor_a = TenantMember(
        id=uuid.uuid4(),
        tenant_id=flow_tenant.id,
        name="Creditor A",
        balance=0,
        role="member",
    )
    creditor_b = TenantMember(
        id=uuid.uuid4(),
        tenant_id=flow_tenant.id,
        name="Creditor B",
        balance=0,
        role="member",
    )
    no_debt = TenantMember(
        id=uuid.uuid4(),
        tenant_id=flow_tenant.id,
        name="No Debt",
        balance=0,
        role="member",
    )
    db_session.add_all([debtor, creditor_a, creditor_b, no_debt])
    await db_session.flush()
    return debtor, creditor_a, creditor_b, no_debt


@pytest_asyncio.fixture
async def flow_user(db_session, flow_tenant):
    from courtpay.auth.password import hash_password

    user = User(
        id=uuid.uuid4(),
        email="flow@example.com",
        password_hash=hash_password("Pass123!"),
        name="Flow User",
        phone="0900000001",
        webhook_secret="flow_secret",  # pragma: allowlist secret
    )
    db_session.add(user)
    await db_session.flush()
    # The merchant secret belongs to an account that runs the group, so its
    # deliveries may attest receipt for any debt in this tenant.
    db_session.add(
        TenantMember(
            tenant_id=flow_tenant.id,
            user_id=user.id,
            name="Treasurer",
            role="admin",
            balance=0,
        )
    )
    await db_session.flush()
    return user


@pytest.mark.asyncio
async def test_full_partial_over_under_payment_flow(
    db_session, flow_tenant, flow_members, flow_user
):
    debtor, creditor_a, creditor_b, no_debt = flow_members

    # 1. Create pending debts
    transfer_service = TransferService(db_session)
    t_a = await transfer_service.create(
        tenant_id=flow_tenant.id,
        cash_out_id=None,
        from_id=debtor.id,
        to_id=creditor_a.id,
        amount=100_000,
        description="Debt A",
        status="pending",
        settlement_method="bank_transfer",
        source="manual",
    )
    t_b = await transfer_service.create(
        tenant_id=flow_tenant.id,
        cash_out_id=None,
        from_id=debtor.id,
        to_id=creditor_b.id,
        amount=60_000,
        description="Debt B",
        status="pending",
        settlement_method="bank_transfer",
        source="manual",
    )
    await db_session.commit()

    await recalculate(db_session, debtor.id)
    await recalculate(db_session, creditor_a.id)
    await recalculate(db_session, creditor_b.id)
    await db_session.commit()

    assert debtor.balance == -160_000
    assert await remaining_debt(db_session, debtor.id) == 160_000

    # 2. Simplified net debts
    calc = DebtCalculationService(db_session)
    net_debts = await calc.get_pairwise_net_debts(flow_tenant.id)
    assert len(net_debts) == 2
    debt_by_creditor = {d.to_member_id: d.net_amount for d in net_debts}
    assert debt_by_creditor[creditor_a.id] == 100_000
    assert debt_by_creditor[creditor_b.id] == 60_000

    # 3. Create net settlement for creditor A
    settlement_service = SettlementService(db_session)
    batch_a = await settlement_service.create_net_settlement(
        tenant_id=flow_tenant.id,
        from_member_id=debtor.id,
        to_member_id=creditor_a.id,
        net_amount=100_000,
        created_by=debtor.id,
    )
    assert batch_a.status == "pending"
    assert batch_a.total_amount == 100_000

    # There is no opposite debt to offset, so the original transfer stays open
    # and becomes the batch's FIFO row.
    await db_session.refresh(t_a)
    assert t_a.status == "pending"

    # 4. Partial payment on net settlement
    updated = await settlement_service.apply_payment(batch_a.id, 50_000)
    assert updated.status == "pending"
    assert updated.paid_amount == 50_000
    assert updated.total_amount == 50_000

    await db_session.refresh(debtor)
    await db_session.refresh(creditor_a)
    assert debtor.balance == -110_000  # owes B 60k + A 50k remaining
    assert creditor_a.balance == 50_000

    # 5. Overpayment on net settlement -> credit
    updated = await settlement_service.apply_payment(batch_a.id, 200_000)
    assert updated.status == "paid"
    assert updated.total_amount == 0
    assert updated.transfer_count == 0

    # Top-up credit created for excess
    topup_stmt = select(Transfer).where(
        Transfer.tenant_id == flow_tenant.id,
        Transfer.from_member_id.is_(None),
        Transfer.to_member_id == debtor.id,
        Transfer.source == "overpayment",
        Transfer.status == "completed",
    )
    topups = list((await db_session.execute(topup_stmt)).scalars().all())
    assert len(topups) == 1
    assert topups[0].amount == 150_000

    await db_session.refresh(debtor)
    assert debtor.balance == 90_000  # credit 150k - debt B 60k
    assert await credit(db_session, debtor.id) == 90_000
    assert await remaining_debt(db_session, debtor.id) == 60_000

    # 6. Manual cash for a member with no invoice debt is refused
    payment_service = PaymentService(db_session, SePayParser())
    with pytest.raises(ValueError, match="No outstanding invoice debt"):
        await payment_service.record_manual(
            flow_tenant.id, no_debt.id, 80_000, "Cash top-up"
        )

    await db_session.refresh(no_debt)
    assert no_debt.balance == 0

    # 7. Webhook partial payment on debt B
    batch_b = await settlement_service.get_or_create_batch(
        tenant_id=flow_tenant.id,
        from_member_id=debtor.id,
        to_member_id=creditor_b.id,
        created_by=debtor.id,
    )

    webhook = await payment_service.process_webhook(
        flow_user.id,
        "sepay",
        {
            "transferAmount": 20_000,
            "content": f"STL{batch_b.id.hex.upper()}",
            "id": "flow_webhook_1",
            "transferType": "in",
            "description": "Partial settlement",
        },
        auth_header=f"Apikey {flow_user.webhook_secret}",
    )
    assert webhook.status == "matched"

    await db_session.refresh(batch_b)
    assert batch_b.status == "pending"
    assert batch_b.paid_amount == 20_000
    assert batch_b.total_amount == 40_000

    await db_session.refresh(debtor)
    assert debtor.balance == 110_000  # credit 150k - debt B 40k remaining
    assert await remaining_debt(db_session, debtor.id) == 40_000
