"""Backend capabilities added for the MCP HTTP adapter consolidation."""

import json
import uuid
from datetime import datetime

import pytest
from httpx import AsyncClient

from courtpay.models.cash_out import CashOut
from courtpay.models.recurring_cash_out import RecurringCashOut
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.services.recurring.service import RecurringService
from courtpay.shared import service_auth
from courtpay.shared.activity import log_activity

SERVICE_KEY = "test-service-key-please-32-chars-min"  # pragma: allowlist secret


@pytest.fixture
def service_key(monkeypatch):
    monkeypatch.setattr(
        service_auth.settings, "SERVICE_API_KEY", SERVICE_KEY, raising=False
    )
    return SERVICE_KEY


def _headers(member: TenantMember, tenant: Tenant) -> dict[str, str]:
    return {
        "X-Service-Key": SERVICE_KEY,
        "X-Member-Id": str(member.id),
        "X-Tenant-Id": str(tenant.id),
    }


async def _tenant_with_members(db_session, roles=("owner", "member", "member")):
    tenant = Tenant(
        id=uuid.uuid4(),
        name="Consolidation Club",
        invite_code=f"con{uuid.uuid4().hex[:8]}",
    )
    db_session.add(tenant)
    members = []
    for index, role in enumerate(roles):
        member = TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            user_id=uuid.uuid4(),
            name=f"{role.title()} {index}",
            balance=0,
            role=role,
            joined_at=datetime.now(),
        )
        db_session.add(member)
        members.append(member)
    await db_session.flush()
    return tenant, members


@pytest.mark.asyncio
async def test_transfer_create_filters_and_status_totals(
    async_client: AsyncClient, db_session, service_key
):
    tenant, (owner, sender, receiver) = await _tenant_with_members(db_session)

    forbidden = await async_client.post(
        f"/api/transfers/{tenant.id}",
        headers=_headers(sender, tenant),
        json={
            "from_member_id": str(receiver.id),
            "to_member_id": str(owner.id),
            "amount": 10_000,
        },
    )
    assert forbidden.status_code == 403

    created = await async_client.post(
        f"/api/transfers/{tenant.id}",
        headers=_headers(sender, tenant),
        json={
            "from_member_id": str(sender.id),
            "to_member_id": str(receiver.id),
            "amount": 50_000,
            "description": "court fee",
        },
    )
    assert created.status_code == 201
    transfer = created.json()
    assert transfer["status"] == "pending"
    assert transfer["amount"] == 50_000

    matching = await async_client.get(
        f"/api/transfers/{tenant.id}",
        headers=_headers(owner, tenant),
        params={
            "from_member_id": str(sender.id),
            "to_member_id": str(receiver.id),
            "status": "pending",
        },
    )
    assert matching.status_code == 200
    assert matching.json()["total"] == 1

    non_matching = await async_client.get(
        f"/api/transfers/{tenant.id}",
        headers=_headers(owner, tenant),
        params={"from_member_id": str(receiver.id)},
    )
    assert non_matching.status_code == 200
    assert non_matching.json()["total"] == 0

    summary = await async_client.get(
        f"/api/transfers/{tenant.id}/debt-summary",
        headers=_headers(owner, tenant),
    )
    assert summary.status_code == 200
    body = summary.json()
    assert body["pending_transfer_count"] >= 1
    assert body["pending_transfer_amount"] >= 50_000


@pytest.mark.asyncio
async def test_discounted_multi_line_receipt_validate_and_create_match(
    async_client: AsyncClient, db_session, service_key
):
    tenant, (owner, jane, _other) = await _tenant_with_members(db_session)
    payload = {
        "paid_by": str(owner.id),
        "title": "Lunch",
        "category": "other",
        "discount_amount": 1501,
        "total_amount": 8999,
        "line_items": [
            {
                "description": "Tea",
                "quantity": 1,
                "unit_price": 3500,
                "split_type": "equal",
                "participant_ids": [str(owner.id)],
            },
            {
                "description": "Rice",
                "quantity": 2,
                "unit_price": 3500,
                "split_type": "equal",
                "participant_ids": [str(owner.id), str(jane.id)],
            },
        ],
    }
    path = f"/api/tenants/{tenant.id}/cash-outs"
    validated = await async_client.post(
        f"{path}/validate", headers=_headers(owner, tenant), json=payload
    )
    assert validated.status_code == 200
    preview = validated.json()
    assert preview["valid"] is True
    assert preview["computed_total"] == 8999

    created = await async_client.post(
        path, headers=_headers(owner, tenant), json=payload
    )
    assert created.status_code == 201
    cash_out = created.json()
    assert cash_out["total_amount"] == 8999
    assert cash_out["discount_amount"] == 1501

    preview_lines = [
        {share["member_id"]: share["share_amount"] for share in line["shares"]}
        for line in preview["line_items"]
    ]
    created_lines = [
        {split["member_id"]: split["share_amount"] for split in line["splits"]}
        for line in cash_out["line_items"]
    ]
    assert created_lines == preview_lines

    preview_totals: dict[str, int] = {}
    created_totals: dict[str, int] = {}
    for lines, totals in ((preview_lines, preview_totals), (created_lines, created_totals)):
        for line in lines:
            for member_id, amount in line.items():
                totals[member_id] = totals.get(member_id, 0) + amount
    assert created_totals == preview_totals
    assert sum(created_totals.values()) == 8999

    mismatch_payload = {**payload, "total_amount": 9000}
    mismatch_preview = await async_client.post(
        f"{path}/validate", headers=_headers(owner, tenant), json=mismatch_payload
    )
    assert mismatch_preview.status_code == 200
    mismatch_body = mismatch_preview.json()
    assert mismatch_body["valid"] is False
    assert any("total_amount" in error for error in mismatch_body["errors"])
    assert all(line["shares"] == [] for line in mismatch_body["line_items"])

    mismatch_create = await async_client.post(
        path, headers=_headers(owner, tenant), json=mismatch_payload
    )
    assert mismatch_create.status_code == 400
    assert "total_amount" in mismatch_create.json()["detail"]


@pytest.mark.asyncio
async def test_note_author_name_and_tenant_lookup_delete(
    async_client: AsyncClient, db_session, service_key
):
    tenant, (owner, member, _other) = await _tenant_with_members(db_session)
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=owner.id,
        paid_by=owner.id,
        title="Shuttle box",
        category="other",
        total_amount=30_000,
        status="open",
    )
    db_session.add(cash_out)
    await db_session.flush()

    added = await async_client.post(
        f"/api/tenants/{tenant.id}/cash-outs/{cash_out.id}/notes",
        headers=_headers(owner, tenant),
        json={"content": "paid by cash"},
    )
    assert added.status_code == 201
    note = added.json()
    assert note["author_name"] == owner.name

    listed = await async_client.get(
        f"/api/tenants/{tenant.id}/cash-outs/{cash_out.id}/notes",
        headers=_headers(owner, tenant),
    )
    assert listed.status_code == 200
    assert listed.json()["items"][0]["author_name"] == owner.name

    deleted = await async_client.delete(
        f"/api/tenants/{tenant.id}/notes/{note['id']}",
        headers=_headers(owner, tenant),
    )
    assert deleted.status_code == 204

    listed_after = await async_client.get(
        f"/api/tenants/{tenant.id}/cash-outs/{cash_out.id}/notes",
        headers=_headers(owner, tenant),
    )
    assert listed_after.json()["total"] == 0


@pytest.mark.asyncio
async def test_recurring_title_search_and_total_amount_update(
    async_client: AsyncClient, db_session, service_key
):
    tenant, (owner, member, _other) = await _tenant_with_members(db_session)
    created = await async_client.post(
        f"/api/tenants/{tenant.id}/recurring",
        headers=_headers(owner, tenant),
        json={
            "paid_by": str(owner.id),
            "title": "Tuesday court",
            "category": "booking",
            "discount_amount": 0,
            "line_items": [
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 200_000,
                    "split_type": "equal",
                    "participant_ids": [str(owner.id), str(member.id)],
                }
            ],
            "cron_pattern": "weekly:tue",
        },
    )
    assert created.status_code == 201
    recurring = created.json()

    matching = await async_client.get(
        f"/api/tenants/{tenant.id}/recurring",
        headers=_headers(owner, tenant),
        params={"title_search": "tuesday"},
    )
    assert matching.status_code == 200
    assert matching.json()["total"] == 1

    missing = await async_client.get(
        f"/api/tenants/{tenant.id}/recurring",
        headers=_headers(owner, tenant),
        params={"title_search": "friday"},
    )
    assert missing.json()["total"] == 0

    updated = await async_client.patch(
        f"/api/tenants/{tenant.id}/recurring/{recurring['id']}",
        headers=_headers(owner, tenant),
        json={"total_amount": 250_000},
    )
    assert updated.status_code == 200
    assert updated.json()["total_amount"] == 250_000

    executed = await async_client.post(
        f"/api/tenants/{tenant.id}/recurring/{recurring['id']}/execute",
        headers=_headers(owner, tenant),
    )
    assert executed.status_code == 200
    cash_out_id = executed.json()["cash_out_id"]
    detail = await async_client.get(
        f"/api/tenants/{tenant.id}/cash-outs/{cash_out_id}",
        headers=_headers(owner, tenant),
    )
    assert detail.status_code == 200
    assert detail.json()["total_amount"] == 250_000


@pytest.mark.asyncio
async def test_recurring_execute_handles_legacy_name_based_rows(db_session):
    tenant, (owner, member, _other) = await _tenant_with_members(db_session)
    recurring = RecurringCashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=owner.id,
        paid_by=owner.id,
        title="Legacy court",
        category="booking",
        total_amount=120_000,
        discount_amount=0,
        line_items=json.dumps(
            [
                {
                    "description": "Legacy court",
                    "quantity": 1,
                    "unit_price": 120_000,
                    "split_type": "equal",
                    "participant_names": [member.name],
                }
            ]
        ),
        cron_pattern="weekly:tue",
        is_active=True,
    )
    db_session.add(recurring)
    await db_session.flush()

    cash_out = await RecurringService(db_session).execute(tenant.id, recurring.id)

    assert cash_out.total_amount == 120_000
    stored = json.loads(recurring.line_items)
    assert stored[0]["participant_ids"] == [str(member.id)]


@pytest.mark.asyncio
async def test_report_unsettled_totals_and_activity_entity_filter(
    async_client: AsyncClient, db_session, service_key
):
    tenant, (owner, _member, _other) = await _tenant_with_members(db_session)
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=owner.id,
        paid_by=owner.id,
        title="Pending expense",
        category="booking",
        total_amount=75_000,
        status="pending_approval",
    )
    db_session.add(cash_out)
    await db_session.flush()

    await log_activity(
        db_session, tenant.id, owner.id, "created", "cash_out", cash_out.id
    )
    await log_activity(
        db_session, tenant.id, owner.id, "created", "member", owner.id
    )

    summary = await async_client.get(
        f"/api/tenants/{tenant.id}/reports/summary",
        headers=_headers(owner, tenant),
    )
    assert summary.status_code == 200
    body = summary.json()
    assert body["cash_outs_unsettled_count"] == 1
    assert body["cash_outs_unsettled_amount"] == 75_000

    monthly = await async_client.get(
        f"/api/tenants/{tenant.id}/reports/monthly",
        headers=_headers(owner, tenant),
    )
    assert monthly.status_code == 200
    assert any(
        row["total_cash_outs_unsettled"] == 75_000 for row in monthly.json()
    )

    activity = await async_client.get(
        f"/api/activity/{tenant.id}",
        headers=_headers(owner, tenant),
        params={"entity_type": "cash_out"},
    )
    assert activity.status_code == 200
    activity_body = activity.json()
    assert activity_body["total"] == 1
    assert activity_body["items"][0]["member_name"] == owner.name
