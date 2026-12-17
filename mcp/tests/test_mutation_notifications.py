"""MCP mutations emit and revoke notification outbox rows like the backend."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from courtpay_mcp.models.notification import Notification
from courtpay_mcp.models.notification_action_token import NotificationActionToken
from courtpay_mcp.models.tenant import Tenant
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
from courtpay_mcp.tools import expense_tools, settlement_tools, transfer_tools


async def _tenant_with_members(db_session, *, roles: dict[str, str] | None = None):
    tenant = Tenant(name="Notify Club", invite_code="NOTIFY1")
    db_session.add(tenant)
    await db_session.flush()
    roles = roles or {}
    alice = TenantMember(
        tenant_id=tenant.id, name="Alice", balance=0, role=roles.get("Alice", "owner")
    )
    bob = TenantMember(
        tenant_id=tenant.id, name="Bob", balance=0, role=roles.get("Bob", "member")
    )
    db_session.add_all([alice, bob])
    await db_session.flush()
    return tenant, alice, bob


async def _notifications(db_session, tenant_id, notification_type):
    rows = (
        await db_session.execute(
            select(Notification)
            .where(
                Notification.tenant_id == tenant_id,
                Notification.type == notification_type,
            )
            .order_by(Notification.created_at.asc(), Notification.id.asc())
        )
    ).scalars()
    return list(rows)


async def _tokens(db_session, target_type, target_id):
    rows = (
        await db_session.execute(
            select(NotificationActionToken).where(
                NotificationActionToken.target_type == target_type,
                NotificationActionToken.target_id == target_id,
            )
        )
    ).scalars()
    return list(rows)


@pytest.mark.asyncio
async def test_expense_update_reissues_approvals_and_delete_revokes_them(db_session):
    tenant, alice, bob = await _tenant_with_members(db_session)
    created = await expense_tools.create_expense(
        db_session,
        str(tenant.id),
        str(alice.id),
        str(alice.id),
        "Court",
        "booking",
        100000,
        "equal",
        [str(alice.id), str(bob.id)],
        requester_member_id=str(alice.id),
    )
    cash_out_id = uuid.UUID(created["data"]["cash_out_id"])

    approvals = await _notifications(db_session, tenant.id, "cash_out_approval")
    assert {row.member_id for row in approvals} == {alice.id, bob.id}
    old_tokens = await _tokens(db_session, "cash_out", cash_out_id)
    assert old_tokens and all(token.revoked_at is None for token in old_tokens)

    updated = await expense_tools.update_expense(
        db_session,
        str(tenant.id),
        str(cash_out_id),
        title="Court 2",
        requester_member_id=str(alice.id),
    )
    assert updated["success"] is True

    # Old links are revoked and fresh approvals with the new terms exist.
    assert all(token.revoked_at is not None for token in old_tokens)
    refreshed_tokens = await _tokens(db_session, "cash_out", cash_out_id)
    assert any(token.revoked_at is None for token in refreshed_tokens)
    assert len(await _notifications(db_session, tenant.id, "cash_out_approval")) > len(
        approvals
    )

    deleted = await expense_tools.delete_expense(
        db_session, str(tenant.id), str(cash_out_id), requester_member_id=str(alice.id)
    )
    assert deleted["data"]["deleted"] is True
    final_tokens = await _tokens(db_session, "cash_out", cash_out_id)
    assert final_tokens and all(token.revoked_at is not None for token in final_tokens)
    for row in await _notifications(db_session, tenant.id, "cash_out_approval"):
        metadata = row.notif_metadata or {}
        assert "actions" not in metadata


@pytest.mark.asyncio
async def test_transfer_update_delete_keeps_settlement_notifications_in_sync(db_session):
    tenant, alice, bob = await _tenant_with_members(db_session)
    created = await transfer_tools.create_transfer(
        db_session,
        str(tenant.id),
        str(alice.id),
        str(bob.id),
        100000,
        description="Court share",
        requester_member_id=str(alice.id),
    )
    transfer_id = uuid.UUID(created["data"]["transfer_id"])

    first_settlements = await _notifications(db_session, tenant.id, "settlement_created")
    assert len(first_settlements) == 1
    first_batch_id = uuid.UUID(
        first_settlements[0].notif_metadata["batch_id"]
    )
    first_tokens = await _tokens(db_session, "settlement", first_batch_id)
    assert first_tokens and all(token.revoked_at is None for token in first_tokens)
    debts = await _notifications(db_session, tenant.id, "debt_transfer_created")
    assert len(debts) == 1 and debts[0].member_id == alice.id

    await transfer_tools.update_transfer(
        db_session,
        str(tenant.id),
        str(transfer_id),
        amount=150000,
        requester_member_id=str(alice.id),
    )
    # The old settlement request is stale: revoked, and the creditor gets a new one.
    assert all(token.revoked_at is not None for token in first_tokens)
    settlements = await _notifications(db_session, tenant.id, "settlement_created")
    assert len(settlements) == 2
    batch_ids = {uuid.UUID(row.notif_metadata["batch_id"]) for row in settlements}
    assert len(batch_ids) == 2 and first_batch_id in batch_ids
    second_batch_id = next(batch_id for batch_id in batch_ids if batch_id != first_batch_id)
    second_tokens = await _tokens(db_session, "settlement", second_batch_id)
    assert second_tokens and any(token.revoked_at is None for token in second_tokens)

    await transfer_tools.update_transfer(
        db_session,
        str(tenant.id),
        str(transfer_id),
        status="progressing",
        requester_member_id=str(alice.id),
    )
    reviews = await _notifications(db_session, tenant.id, "transfer_approval")
    assert len(reviews) == 1 and reviews[0].member_id == bob.id
    review_tokens = await _tokens(db_session, "transfer", transfer_id)
    assert review_tokens and any(token.revoked_at is None for token in review_tokens)

    await transfer_tools.delete_transfer(
        db_session, str(tenant.id), str(transfer_id), requester_member_id=str(alice.id)
    )
    assert all(token.revoked_at is not None for token in review_tokens)
    assert all(token.revoked_at is not None for token in second_tokens)
    for row in await _notifications(db_session, tenant.id, "settlement_created"):
        metadata = row.notif_metadata or {}
        assert "actions" not in metadata


@pytest.mark.asyncio
async def test_confirm_settlement_notifies_debtor_and_revokes_actions(db_session):
    tenant, alice, bob = await _tenant_with_members(db_session)
    created = await transfer_tools.create_transfer(
        db_session,
        str(tenant.id),
        str(alice.id),
        str(bob.id),
        80000,
        description="Court share",
        requester_member_id=str(alice.id),
    )
    assert created["success"] is True

    settlements = await _notifications(db_session, tenant.id, "settlement_created")
    batch_id = uuid.UUID(settlements[0].notif_metadata["batch_id"])
    tokens = await _tokens(db_session, "settlement", batch_id)
    assert tokens and all(token.revoked_at is None for token in tokens)

    token_tenant = tenant_id_var.set(str(tenant.id))
    token_member = member_id_var.set(str(bob.id))
    try:
        result = await settlement_tools.confirm_settlement(
            db_session, str(tenant.id), str(batch_id)
        )
    finally:
        tenant_id_var.reset(token_tenant)
        member_id_var.reset(token_member)

    assert result["success"] is True
    assert result["data"]["status"] == "paid"
    assert all(token.revoked_at is not None for token in tokens)
    confirmed = await _notifications(db_session, tenant.id, "settlement_confirmed")
    assert len(confirmed) == 1 and confirmed[0].member_id == alice.id
