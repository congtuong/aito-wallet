"""Regression tests for the audit's authorization and ledger repairs.

Each test pins one boundary that used to be reachable: a webhook settling a
debt it does not own, a debtor confirming their own settlement, editing a
closed expense into new debt, an archived member still acting, a tenant UUID
leaking its invite code, cross-tenant notification injection, declined RSVPs
being billed, self-promotion to owner, and a PIN session widening into the
account.
"""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import verify_token
from courtpay.models.notification import Notification
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.services.auth.ghost_login import GhostLoginService
from courtpay.services.auth.pin_reset import PinResetService
from courtpay.services.cache.service import InMemoryCacheService
from courtpay.services.tenants.service import TenantService
from courtpay.shared.repository import SQLAlchemyRepository
from tests.conftest import register_user_via_api


async def _sign_up(client, db, monkeypatch, email: str, name: str):
    """A verified account plus its bearer token, as the API hands them out."""
    body = await register_user_via_api(
        async_client=client,
        email=email,
        name=name,
        phone=f"+8490{uuid.uuid4().int % 10**7:07d}",
        monkeypatch=monkeypatch,
    )
    user = await db.get(User, uuid.UUID(body["user_id"]))
    assert user is not None
    return user, {"Authorization": f"Bearer {body['access_token']}"}


def _member(
    tenant: Tenant,
    *,
    user: User | None,
    name: str,
    role: str = "member",
    phone: str | None = None,
) -> TenantMember:
    return TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user.id if user else None,
        name=name,
        role=role,
        balance=0,
        phone=phone or f"+8490{uuid.uuid4().int % 10**7:07d}",
    )


async def _club(db: AsyncSession, owner: User) -> tuple[Tenant, TenantMember]:
    """A tenant owned by *owner*, plus the owner's member row."""
    tenant = await TenantService(db).create(owner.id, "Audit Club")
    tenant.share_token = uuid.uuid4()
    await db.flush()
    rows = await SQLAlchemyRepository(TenantMember, db).get_all(
        tenant_id=tenant.id, user_id=owner.id
    )
    return tenant, rows[0]


def _webhook_payload(transaction_id: str, transfer: Transfer, amount: int) -> dict:
    return {
        "id": transaction_id,
        "transferType": "in",
        "transferAmount": amount,
        "content": f"BM{transfer.id.hex.upper()}",
    }


@pytest.mark.asyncio
async def test_webhook_cannot_settle_a_debt_it_does_not_own(
    async_client, db_session, monkeypatch
):
    """Only the creditor's own merchant account may mark a debt paid."""
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "own@example.com", "Owner")
    debtor, _ = await _sign_up(
        async_client, db_session, monkeypatch, "debtor@example.com", "Debtor"
    )
    creditor, _ = await _sign_up(
        async_client, db_session, monkeypatch, "creditor@example.com", "Creditor"
    )
    tenant, _ = await _club(db_session, owner)
    debtor_member = _member(tenant, user=debtor, name="Debtor")
    creditor_member = _member(tenant, user=creditor, name="Creditor")
    db_session.add_all([debtor_member, creditor_member])
    await db_session.flush()

    transfer = Transfer(
        tenant_id=tenant.id,
        from_member_id=debtor_member.id,
        to_member_id=creditor_member.id,
        amount=100_000,
        created_by=debtor_member.id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db_session.add(transfer)
    await db_session.flush()

    # The debtor holds their own secret: that proves who they are, not
    # that the money reached the creditor.
    response = await async_client.post(
        f"/api/webhooks/sepay/{debtor.id}",
        headers={"Authorization": f"Apikey {debtor.webhook_secret}"},
        json=_webhook_payload("audit-1", transfer, 100_000),
    )
    assert response.status_code == 200
    await db_session.refresh(transfer)
    assert transfer.status == "pending"

    # The creditor's account is the one that can attest the receipt.
    response = await async_client.post(
        f"/api/webhooks/sepay/{creditor.id}",
        headers={"Authorization": f"Apikey {creditor.webhook_secret}"},
        json=_webhook_payload("audit-2", transfer, 100_000),
    )
    assert response.status_code == 200
    await db_session.refresh(transfer)
    assert transfer.status == "completed"
    assert transfer.paid_amount == 100_000


@pytest.mark.asyncio
async def test_debtor_cannot_confirm_settlement_or_mint_credit(
    async_client, db_session, monkeypatch
):
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "s-own@example.com", "Owner")
    debtor, debtor_headers = await _sign_up(
        async_client, db_session, monkeypatch, "s-debtor@example.com", "Debtor"
    )
    creditor, creditor_headers = await _sign_up(
        async_client, db_session, monkeypatch, "s-credit@example.com", "Creditor"
    )
    tenant, _ = await _club(db_session, owner)
    debtor_member = _member(tenant, user=debtor, name="Debtor")
    creditor_member = _member(tenant, user=creditor, name="Creditor")
    db_session.add_all([debtor_member, creditor_member])
    await db_session.flush()

    # The settlement flow works on real debts, which come from invoices (a
    # closed cash-out), not from the payment-claim endpoint.
    from courtpay.services.transfers.service import TransferService

    await TransferService(db_session).create(
        tenant_id=tenant.id,
        cash_out_id=None,
        from_id=debtor_member.id,
        to_id=creditor_member.id,
        amount=100_000,
        created_by=debtor_member.id,
        status="pending",
    )

    batch = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=debtor_headers,
        json={"to_member_id": str(creditor_member.id)},
    )
    assert batch.status_code == 200
    batch_id = batch.json()["batch"]["id"]

    denied = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=debtor_headers,
        json={"paid_amount": 1_000_000},
    )
    assert denied.status_code == 403

    over = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=creditor_headers,
        json={"paid_amount": 1_000_001},
    )
    assert over.status_code == 400

    paid = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=creditor_headers,
        json={"paid_amount": 100_000},
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"

    credits = (
        await db_session.execute(
            select(Transfer).where(
                Transfer.tenant_id == tenant.id,
                Transfer.source == "overpayment",
            )
        )
    ).scalars().all()
    assert credits == []


@pytest.mark.asyncio
async def test_editing_a_closed_expense_returns_it_to_approval(
    async_client, db_session, monkeypatch
):
    """A new participant is never charged without voting on the new terms."""
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "e-own@example.com", "Owner")
    payer, payer_headers = await _sign_up(
        async_client, db_session, monkeypatch, "e-payer@example.com", "Payer"
    )
    other, _ = await _sign_up(async_client, db_session, monkeypatch, "e-other@example.com", "Other")
    tenant, _ = await _club(db_session, owner)
    payer_member = _member(tenant, user=payer, name="Payer")
    other_member = _member(tenant, user=other, name="Other")
    db_session.add_all([payer_member, other_member])
    await db_session.flush()

    created = await async_client.post(
        f"/api/tenants/{tenant.id}/cash-outs",
        headers=payer_headers,
        json={
            "paid_by": str(payer_member.id),
            "category": "other",
            "line_items": [
                {
                    "description": "Solo",
                    "unit_price": 100_000,
                    "participant_ids": [str(payer_member.id)],
                }
            ],
        },
    )
    assert created.status_code == 201
    assert created.json()["status"] == "closed"
    cash_out_id = created.json()["id"]

    # ``quantity`` is omitted on purpose: the schema default must survive
    # the update serialization (it used to raise KeyError -> 500).
    patched = await async_client.patch(
        f"/api/tenants/{tenant.id}/cash-outs/{cash_out_id}",
        headers=payer_headers,
        json={
            "line_items": [
                {
                    "description": "Now split",
                    "unit_price": 100_000,
                    "participant_ids": [str(payer_member.id), str(other_member.id)],
                    "split_type": "custom",
                    "custom_amounts": {
                        str(payer_member.id): 1,
                        str(other_member.id): 99_999,
                    },
                }
            ]
        },
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["status"] == "pending_approval"

    debts = (
        await db_session.execute(
            select(Transfer).where(
                Transfer.tenant_id == tenant.id,
                Transfer.status.in_(("pending", "progressing", "partially_paid")),
            )
        )
    ).scalars().all()
    assert debts == []


@pytest.mark.asyncio
async def test_archived_member_token_stops_working(
    async_client, db_session, monkeypatch
):
    owner, owner_headers = await _sign_up(
        async_client, db_session, monkeypatch, "a-own@example.com", "Owner"
    )
    leaver, leaver_headers = await _sign_up(
        async_client, db_session, monkeypatch, "a-leaver@example.com", "Leaver"
    )
    tenant, _ = await _club(db_session, owner)
    leaver_member = _member(tenant, user=leaver, name="Leaver")
    db_session.add(leaver_member)
    await db_session.flush()

    before = await async_client.get(
        f"/api/tenants/{tenant.id}/members/me", headers=leaver_headers
    )
    assert before.status_code == 200

    removed = await async_client.delete(
        f"/api/tenants/{tenant.id}/members/{leaver_member.id}", headers=owner_headers
    )
    assert removed.status_code == 204

    after = await async_client.get(
        f"/api/tenants/{tenant.id}/members/me", headers=leaver_headers
    )
    assert after.status_code in (403, 404)

    # The verified-member dependency used by events is a separate lookup and
    # must apply the same rule.
    event = await async_client.post(
        f"/api/tenants/{tenant.id}/events",
        headers=leaver_headers,
        json={"title": "After removal"},
    )
    assert event.status_code == 403


@pytest.mark.asyncio
async def test_tenant_details_are_membership_only(
    async_client, db_session, monkeypatch
):
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "t-own@example.com", "Owner")
    _, stranger_headers = await _sign_up(
        async_client, db_session, monkeypatch, "t-stranger@example.com", "Stranger"
    )
    tenant, _ = await _club(db_session, owner)

    response = await async_client.get(
        f"/api/tenants/{tenant.id}", headers=stranger_headers
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_notification_recipient_must_belong_to_the_tenant(
    async_client, db_session, monkeypatch
):
    owner, owner_headers = await _sign_up(
        async_client, db_session, monkeypatch, "n-own@example.com", "Owner"
    )
    outsider, _ = await _sign_up(
        async_client, db_session, monkeypatch, "n-out@example.com", "Outsider"
    )
    tenant, _ = await _club(db_session, owner)
    other_tenant, _ = await _club(db_session, outsider)
    foreign_member = _member(other_tenant, user=outsider, name="Outsider", role="member")
    db_session.add(foreign_member)
    await db_session.flush()

    injection = await async_client.post(
        f"/api/notifications/{tenant.id}",
        headers=owner_headers,
        json={
            "member_id": str(foreign_member.id),
            "type": "audit",
            "title": "Injected",
        },
    )
    assert injection.status_code == 404
    assert (await db_session.execute(select(Notification))).scalars().all() == []


@pytest.mark.asyncio
async def test_event_conversion_bills_only_attendees(
    async_client, db_session, monkeypatch
):
    owner, owner_headers = await _sign_up(
        async_client, db_session, monkeypatch, "c-own@example.com", "Owner"
    )
    yes_user, yes_headers = await _sign_up(
        async_client, db_session, monkeypatch, "c-yes@example.com", "Yes"
    )
    no_user, no_headers = await _sign_up(
        async_client, db_session, monkeypatch, "c-no@example.com", "No"
    )
    tenant, owner_member = await _club(db_session, owner)
    yes_member = _member(tenant, user=yes_user, name="Yes")
    no_member = _member(tenant, user=no_user, name="No")
    db_session.add_all([yes_member, no_member])
    await db_session.flush()

    event = await async_client.post(
        f"/api/tenants/{tenant.id}/events",
        headers=owner_headers,
        json={"title": "Friday session"},
    )
    event_id = event.json()["id"]
    await async_client.post(
        f"/api/tenants/{tenant.id}/events/{event_id}/vote",
        headers=yes_headers,
        json={"vote_kind": "yes"},
    )
    await async_client.post(
        f"/api/tenants/{tenant.id}/events/{event_id}/vote",
        headers=no_headers,
        json={"vote_kind": "no"},
    )
    await async_client.post(
        f"/api/tenants/{tenant.id}/events/{event_id}/close-voting",
        headers=owner_headers,
    )

    converted = await async_client.post(
        f"/api/tenants/{tenant.id}/events/{event_id}/convert",
        headers=owner_headers,
        json={
            "paid_by_member_id": str(owner_member.id),
            "total_amount": 200_000,
            "split_type": "equal",
        },
    )
    assert converted.status_code == 200, converted.text
    cash_out_id = converted.json()["cash_out_id"]

    detail = await async_client.get(
        f"/api/tenants/{tenant.id}/cash-outs/{cash_out_id}", headers=owner_headers
    )
    billed = {
        split["member_id"]
        for item in detail.json()["line_items"]
        for split in item["splits"]
    }
    assert str(yes_member.id) in billed
    assert str(no_member.id) not in billed


@pytest.mark.asyncio
async def test_admin_cannot_promote_themselves_to_owner(
    async_client, db_session, monkeypatch
):
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "r-own@example.com", "Owner")
    admin, admin_headers = await _sign_up(
        async_client, db_session, monkeypatch, "r-admin@example.com", "Admin"
    )
    tenant, _ = await _club(db_session, owner)
    admin_member = _member(tenant, user=admin, name="Admin", role="admin")
    db_session.add(admin_member)
    await db_session.flush()

    response = await async_client.patch(
        f"/api/tenants/{tenant.id}/members/{admin_member.id}",
        headers=admin_headers,
        json={"role": "owner"},
    )
    assert response.status_code == 403
    await db_session.refresh(admin_member)
    assert admin_member.role == "admin"


@pytest.mark.asyncio
async def test_pin_session_stays_member_scoped_through_refresh(
    async_client, db_session, monkeypatch
):
    owner, _ = await _sign_up(
        async_client, db_session, monkeypatch, "p-own@example.com", "Owner"
    )
    linked, linked_headers = await _sign_up(
        async_client, db_session, monkeypatch, "p-linked@example.com", "Linked"
    )
    tenant, _ = await _club(db_session, owner)
    linked_member = _member(tenant, user=linked, name="Linked")
    db_session.add(linked_member)
    await db_session.flush()

    # The account holder sets their own PIN (admins may not).
    await PinResetService(db_session).set_pin(
        tenant_id=tenant.id,
        member_id=linked_member.id,
        pin="123456",
        actor_member_id=linked_member.id,
        actor_user_id=linked.id,
        allow_linked_account=True,
    )
    await db_session.flush()

    pair = await GhostLoginService(
        db_session, cache=InMemoryCacheService()
    ).login(
        share_token=str(tenant.share_token),
        member_id=linked_member.id,
        pin="123456",
        ip="127.0.0.1",
        user_agent="pytest",
    )
    await db_session.flush()

    refreshed_response = await async_client.post(
        "/api/auth/refresh", json={"refresh_token": pair["refresh_token"]}
    )
    assert refreshed_response.status_code == 200
    refreshed = refreshed_response.json()
    assert refreshed["tenant_id"] == str(tenant.id)
    assert refreshed["member_id"] == str(linked_member.id)
    payload = verify_token(refreshed["access_token"])
    assert payload["ghost"] is True
    assert payload["member_id"] == str(linked_member.id)
    assert payload["tenant_id"] == str(tenant.id)

    # The PIN session still acts as the member...
    member_view = await async_client.get(
        f"/api/tenants/{tenant.id}/members/me",
        headers={"Authorization": f"Bearer {refreshed['access_token']}"},
    )
    assert member_view.status_code == 200
    assert member_view.json()["id"] == str(linked_member.id)

    # ...but never as the account.
    account_view = await async_client.get(
        "/api/auth/me/webhook-secret",
        headers={"Authorization": f"Bearer {refreshed['access_token']}"},
    )
    assert account_view.status_code == 401

    # The account's own session is unaffected.
    still_ok = await async_client.get(
        f"/api/tenants/{tenant.id}/members/me", headers=linked_headers
    )
    assert still_ok.status_code == 200


@pytest.mark.asyncio
async def test_admin_cannot_create_an_owner_ghost(
    async_client, db_session, monkeypatch
):
    """An admin must not mint an owner (and its PIN) for themselves.

    The full chain used to be: POST a member with ``role: "owner"`` -> the
    response carries that ghost's PIN -> ghost-login -> owner-only actions
    such as tenant deletion. Creating an owner is an ownership grant, so it
    is held to the same owner-only rule as changing one.
    """
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "g-own@example.com", "Owner")
    admin, admin_headers = await _sign_up(
        async_client, db_session, monkeypatch, "g-admin@example.com", "Admin"
    )
    tenant, _ = await _club(db_session, owner)
    db_session.add(_member(tenant, user=admin, name="Admin", role="admin"))
    await db_session.flush()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/members",
        headers=admin_headers,
        json={"name": "Rogue Owner", "phone": "+84901112233", "role": "owner"},
    )
    assert response.status_code == 403
    assert "pin" not in response.text

    created = (
        await db_session.execute(
            select(TenantMember).where(TenantMember.phone == "+84901112233")
        )
    ).scalars().all()
    assert created == []


@pytest.mark.asyncio
async def test_admin_member_creation_cannot_grant_tenant_admin(
    async_client, db_session, monkeypatch
):
    """``tenant_admin`` is staff-equivalent, so it is an owner-only grant too."""
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "t-own2@example.com", "Owner")
    admin, admin_headers = await _sign_up(
        async_client, db_session, monkeypatch, "t-admin2@example.com", "Admin"
    )
    tenant, _ = await _club(db_session, owner)
    db_session.add(_member(tenant, user=admin, name="Admin", role="admin"))
    await db_session.flush()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/members",
        headers=admin_headers,
        json={"name": "Rogue", "phone": "+84901112244", "role": "tenant_admin"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_can_still_create_plain_members(
    async_client, db_session, monkeypatch
):
    """The ownership rule must not block ordinary roster management."""
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "m-own@example.com", "Owner")
    admin, admin_headers = await _sign_up(
        async_client, db_session, monkeypatch, "m-admin@example.com", "Admin"
    )
    tenant, _ = await _club(db_session, owner)
    db_session.add(_member(tenant, user=admin, name="Admin", role="admin"))
    await db_session.flush()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/members",
        headers=admin_headers,
        json={"name": "New Player", "phone": "+84901112255"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "member"
    assert response.json()["pin"]


@pytest.mark.asyncio
async def test_owner_can_still_create_a_co_owner(
    async_client, db_session, monkeypatch
):
    """A legitimate ownership grant is still possible."""
    owner, owner_headers = await _sign_up(
        async_client, db_session, monkeypatch, "o-own@example.com", "Owner"
    )
    tenant, _ = await _club(db_session, owner)

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/members",
        headers=owner_headers,
        json={"name": "Co Owner", "phone": "+84901112266", "role": "owner"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "owner"


@pytest.mark.asyncio
async def test_admin_cannot_merge_an_owner_into_a_row_they_control(
    async_client, db_session, monkeypatch
):
    """Merge carries the stronger role onto the survivor — owner-only.

    Otherwise an admin folds the owner into a ghost they can PIN-reset and
    inherits the tenant without ever calling the role endpoint.
    """
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "mg-own@example.com", "Owner")
    admin, admin_headers = await _sign_up(
        async_client, db_session, monkeypatch, "mg-admin@example.com", "Admin"
    )
    tenant, owner_member = await _club(db_session, owner)
    db_session.add(_member(tenant, user=admin, name="Admin", role="admin"))
    ghost = _member(tenant, user=None, name="Ghost")
    db_session.add(ghost)
    await db_session.flush()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/members/{owner_member.id}/merge",
        headers=admin_headers,
        json={"target_member_id": str(ghost.id)},
    )
    assert response.status_code == 403

    await db_session.refresh(owner_member)
    await db_session.refresh(ghost)
    assert owner_member.archived_at is None
    assert ghost.role == "member"


@pytest.mark.asyncio
async def test_admin_cannot_restore_an_archived_owner(
    async_client, db_session, monkeypatch
):
    """A restore brings the row's role back, so an owner row is owner-gated."""
    from datetime import datetime

    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "rs-own@example.com", "Owner")
    admin, admin_headers = await _sign_up(
        async_client, db_session, monkeypatch, "rs-admin@example.com", "Admin"
    )
    tenant, _ = await _club(db_session, owner)
    db_session.add(_member(tenant, user=admin, name="Admin", role="admin"))
    archived_owner = _member(tenant, user=None, name="Old Owner", role="owner")
    archived_member = _member(tenant, user=None, name="Old Member")
    archived_owner.archived_at = datetime.now()
    archived_member.archived_at = datetime.now()
    db_session.add_all([archived_owner, archived_member])
    await db_session.flush()

    denied = await async_client.post(
        f"/api/tenants/{tenant.id}/members/{archived_owner.id}/restore",
        headers=admin_headers,
    )
    assert denied.status_code == 403

    allowed = await async_client.post(
        f"/api/tenants/{tenant.id}/members/{archived_member.id}/restore",
        headers=admin_headers,
    )
    assert allowed.status_code == 200


@pytest.mark.asyncio
async def test_pin_refresh_survives_a_password_change(
    async_client, db_session, monkeypatch
):
    """A refreshed PIN session must carry the account's live version.

    The tenant path compares ``password_version`` on every request, so a
    refreshed linked-member token minted with 0 would 401 for anyone who
    ever changed their password.
    """
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "v-own@example.com", "Owner")
    linked, _ = await _sign_up(
        async_client, db_session, monkeypatch, "v-linked@example.com", "Linked"
    )
    tenant, _ = await _club(db_session, owner)
    member = _member(tenant, user=linked, name="Linked")
    db_session.add(member)
    await db_session.flush()

    # The account has rotated its password at least once.
    linked.password_version = 1
    await db_session.flush()

    await PinResetService(db_session).set_pin(
        tenant_id=tenant.id,
        member_id=member.id,
        pin="123456",
        actor_member_id=member.id,
        actor_user_id=linked.id,
        allow_linked_account=True,
    )
    await db_session.flush()

    pair = await GhostLoginService(db_session, cache=InMemoryCacheService()).login(
        share_token=str(tenant.share_token),
        member_id=member.id,
        pin="123456",
        ip="127.0.0.1",
        user_agent="pytest",
    )
    await db_session.flush()

    refreshed = await async_client.post(
        "/api/auth/refresh", json={"refresh_token": pair["refresh_token"]}
    )
    assert refreshed.status_code == 200
    token = refreshed.json()["access_token"]
    assert verify_token(token)["password_version"] == 1

    # The tenant-scoped dependency checks that claim against the live row.
    member_view = await async_client.get(
        f"/api/tenants/{tenant.id}/members/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert member_view.status_code == 200


@pytest.mark.asyncio
async def test_note_edit_does_not_reopen_a_closed_expense(
    async_client, db_session, monkeypatch
):
    """Editing a title/note must not withdraw debts or clear approvals."""
    from courtpay.services.cash_outs.service import CashOutService

    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "n-own2@example.com", "Owner")
    payer, _ = await _sign_up(
        async_client, db_session, monkeypatch, "n-payer@example.com", "Payer"
    )
    other, _ = await _sign_up(
        async_client, db_session, monkeypatch, "n-other@example.com", "Other"
    )
    tenant, _ = await _club(db_session, owner)
    payer_member = _member(tenant, user=payer, name="Payer")
    other_member = _member(tenant, user=other, name="Other")
    db_session.add_all([payer_member, other_member])
    await db_session.flush()

    service = CashOutService(db_session)
    items = [
        {
            "description": "Court",
            "quantity": 1,
            "unit_price": 100_000,
            "participant_ids": [payer_member.id, other_member.id],
        }
    ]
    cash_out = await service.create(
        tenant_id=tenant.id,
        created_by=payer_member.id,
        paid_by=payer_member.id,
        title="Court",
        category="booking",
        line_items_data=items,
    )
    # A two-person expense needs both approvals (majority of 2 is 2).
    await service.cast_vote(cash_out.id, payer_member.id, "approve")
    await service.cast_vote(cash_out.id, other_member.id, "approve")
    await db_session.flush()
    cash_out = await service._get_with_details(cash_out.id)
    assert cash_out.status == "closed"

    # The edit form always resubmits payer/discount/items; only the title
    # and notes differ here.
    updated = await service.update(
        cash_out.id,
        title="Renamed",
        notes="note only",
        paid_by=payer_member.id,
        discount_amount=0,
        line_items_data=items,
    )
    assert updated.status == "closed"
    assert updated.title == "Renamed"

    from courtpay.models.transfer import Transfer

    live = (
        await db_session.execute(
            select(Transfer).where(
                Transfer.cash_out_id == cash_out.id,
                Transfer.status.in_(("pending", "progressing", "partially_paid")),
            )
        )
    ).scalars().all()
    assert len(live) == 1

    # A real change still re-opens approval.
    changed = await service.update(
        cash_out.id,
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 200_000,
                "participant_ids": [payer_member.id, other_member.id],
            }
        ],
    )
    assert changed.status == "pending_approval"


@pytest.mark.asyncio
async def test_owner_cannot_leave_only_a_tenant_admin(
    async_client, db_session, monkeypatch
):
    """``tenant_admin`` cannot delete a tenant, so it cannot replace an owner."""
    owner, owner_headers = await _sign_up(
        async_client, db_session, monkeypatch, "l-own@example.com", "Owner"
    )
    tenant, owner_member = await _club(db_session, owner)
    db_session.add(_member(tenant, user=None, name="Staff", role="tenant_admin"))
    await db_session.flush()

    response = await async_client.patch(
        f"/api/tenants/{tenant.id}/members/{owner_member.id}",
        headers=owner_headers,
        json={"role": "member"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_member_responses_never_expose_the_pin_hash(
    async_client, db_session, monkeypatch
):
    """A six-digit PIN's bcrypt hash must not leave the server."""
    owner, owner_headers = await _sign_up(
        async_client, db_session, monkeypatch, "h-own@example.com", "Owner"
    )
    tenant, _ = await _club(db_session, owner)
    ghost = _member(tenant, user=None, name="Ghost")
    db_session.add(ghost)
    await db_session.flush()
    from courtpay.auth.password import hash_password

    ghost.pin_hash = hash_password("123456")
    await db_session.flush()

    listing = await async_client.get(
        f"/api/tenants/{tenant.id}/members", headers=owner_headers
    )
    assert listing.status_code == 200
    assert "pin_hash" not in listing.text
    assert "has_pin" in listing.text

    own = await async_client.get(
        f"/api/tenants/{tenant.id}/members/me", headers=owner_headers
    )
    assert own.status_code == 200
    assert "pin_hash" not in own.text


@pytest.mark.asyncio
async def test_second_installment_settles_a_partially_paid_debt(
    async_client, db_session, monkeypatch
):
    """A follow-up bank installment still matches the same debt."""
    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "i-own@example.com", "Owner")
    debtor, _ = await _sign_up(
        async_client, db_session, monkeypatch, "i-debtor@example.com", "Debtor"
    )
    creditor, _ = await _sign_up(
        async_client, db_session, monkeypatch, "i-credit@example.com", "Creditor"
    )
    tenant, _ = await _club(db_session, owner)
    debtor_member = _member(tenant, user=debtor, name="Debtor")
    creditor_member = _member(tenant, user=creditor, name="Creditor")
    db_session.add_all([debtor_member, creditor_member])
    await db_session.flush()

    transfer = Transfer(
        tenant_id=tenant.id,
        from_member_id=debtor_member.id,
        to_member_id=creditor_member.id,
        amount=100_000,
        created_by=debtor_member.id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db_session.add(transfer)
    await db_session.flush()

    first = await async_client.post(
        f"/api/webhooks/sepay/{creditor.id}",
        headers={"Authorization": f"Apikey {creditor.webhook_secret}"},
        json=_webhook_payload("inst-1", transfer, 30_000),
    )
    assert first.status_code == 200
    await db_session.refresh(transfer)
    assert transfer.paid_amount == 30_000

    second = await async_client.post(
        f"/api/webhooks/sepay/{creditor.id}",
        headers={"Authorization": f"Apikey {creditor.webhook_secret}"},
        json=_webhook_payload("inst-2", transfer, 70_000),
    )
    assert second.status_code == 200
    await db_session.refresh(transfer)
    assert transfer.status == "completed"
    assert transfer.paid_amount == 100_000


@pytest.mark.asyncio
async def test_settlement_rejects_another_tenants_bank_config(
    async_client, db_session, monkeypatch
):
    """A batch may not point the QR at an account from another tenant."""
    from courtpay.models.bank_config import BankConfig

    owner, _ = await _sign_up(async_client, db_session, monkeypatch, "b-own@example.com", "Owner")
    other_owner, other_headers = await _sign_up(
        async_client, db_session, monkeypatch, "b-other@example.com", "Other"
    )
    tenant, _ = await _club(db_session, owner)
    other_tenant, _ = await _club(db_session, other_owner)

    foreign = BankConfig(
        tenant_id=other_tenant.id,
        bank_bin="970436",
        bank_name="Foreign Bank",
        bank_short_name="FB",
        bank_account_number="999999999",
        bank_account_name="FOREIGN ACCOUNT",
        is_default=True,
    )
    db_session.add(foreign)
    debtor_member = _member(tenant, user=other_owner, name="Debtor")
    creditor_member = _member(tenant, user=owner, name="Creditor")
    db_session.add_all([debtor_member, creditor_member])
    await db_session.flush()

    transfer = Transfer(
        tenant_id=tenant.id,
        from_member_id=debtor_member.id,
        to_member_id=creditor_member.id,
        amount=50_000,
        created_by=debtor_member.id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db_session.add(transfer)
    await db_session.flush()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=other_headers,
        json={
            "to_member_id": str(creditor_member.id),
            "bank_config_id": str(foreign.id),
        },
    )
    assert response.status_code == 400
