"""TDD tests for event MCP tools."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from courtpay_mcp.models.tenant import Tenant
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.tools.event_tools import (
    create_event,
    event_close_voting,
    event_convert,
    event_vote,
    get_or_create_share_token,
    list_events,
)


@pytest.fixture
async def host_tenant(db_session):
    """Create a tenant with one host member."""
    tenant = Tenant(name="Event Court", invite_code="EVENT123")
    db_session.add(tenant)
    await db_session.flush()
    host = TenantMember(tenant_id=tenant.id, name="Host", role="owner", balance=0)
    db_session.add(host)
    await db_session.flush()
    return tenant, host


@pytest.fixture
async def multi_tenant(db_session):
    """Tenant with host + 3 voters."""
    tenant = Tenant(name="Multi Court", invite_code="MULTI123")
    db_session.add(tenant)
    await db_session.flush()
    host = TenantMember(tenant_id=tenant.id, name="Host", role="owner", balance=0)
    v1 = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    v2 = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    v3 = TenantMember(tenant_id=tenant.id, name="Carol", balance=0)
    db_session.add_all([host, v1, v2, v3])
    await db_session.flush()
    return tenant, host, v1, v2, v3


@pytest.mark.asyncio
async def test_create_event(db_session, host_tenant):
    tenant, host = host_tenant
    result = await create_event(
        db_session,
        str(tenant.id),
        title="Sunday Match",
        description="Badminton 7pm",
        location="Court A",
        requester_member_id=str(host.id),
    )
    assert result["success"] is True
    assert result["data"]["title"] == "Sunday Match"
    assert result["data"]["status"] == "open"
    assert "event_id" in result["data"]
    assert result["data"]["created_by_name"] == "Host"


@pytest.mark.asyncio
async def test_create_event_notifies_other_members(db_session, multi_tenant):
    from courtpay_mcp.models.notification import Notification

    tenant, host, v1, v2, v3 = multi_tenant
    result = await create_event(
        db_session,
        str(tenant.id),
        title="Sunday Match",
        start_time="2026-10-04T10:00:00Z",
        location="Court A",
        requester_member_id=str(host.id),
    )
    assert result["success"] is True
    event_id = result["data"]["event_id"]

    rows = (
        (
            await db_session.execute(
                select(Notification).where(
                    Notification.tenant_id == tenant.id,
                    Notification.type == "event_created",
                )
            )
        )
        .scalars()
        .all()
    )
    # Everyone except the creator, in-app only (MCP cannot reach external
    # channels without the preference/transport checks).
    assert {row.member_id for row in rows} == {v1.id, v2.id, v3.id}
    for row in rows:
        assert row.title == "Sự kiện mới: Sunday Match"
        assert "Court A" in row.message
        assert set(row.delivery_status) == {"in_app"}
        assert row.notif_metadata["event_id"] == event_id
        assert row.notif_metadata["links"] == {
            "app": f"/t/{tenant.id}/events",
            "share": f"/t/{tenant.id}/share/events/{event_id}",
        }


@pytest.mark.asyncio
async def test_create_event_rejects_blank_title(db_session, host_tenant):
    tenant, host = host_tenant
    with pytest.raises(ValueError, match="title must be"):
        await create_event(
            db_session,
            str(tenant.id),
            title="   ",
            requester_member_id=str(host.id),
        )


@pytest.mark.asyncio
async def test_list_events_empty(db_session, host_tenant):
    tenant, _ = host_tenant
    result = await list_events(db_session, str(tenant.id))
    assert result["success"] is True
    assert result["data"]["events"] == []


@pytest.mark.asyncio
async def test_list_events_with_vote_counts(db_session, multi_tenant):
    tenant, host, v1, v2, _v3 = multi_tenant
    await create_event(
        db_session,
        str(tenant.id),
        title="Open Day",
        requester_member_id=str(host.id),
    )
    await create_event(
        db_session,
        str(tenant.id),
        title="Closed Soon",
        requester_member_id=str(host.id),
    )
    # Vote twice on first event
    await event_vote(
        db_session,
        str(tenant.id),
        event_id=str(
            (await list_events(db_session, str(tenant.id)))["data"]["events"][0]["id"]
        ),
        requester_member_id=str(v1.id),
    )

    result = await list_events(db_session, str(tenant.id))
    assert result["success"] is True
    assert len(result["data"]["events"]) == 2
    counts = {e["title"]: e["vote_count"] for e in result["data"]["events"]}
    assert counts["Open Day"] == 1
    assert counts["Closed Soon"] == 0


@pytest.mark.asyncio
async def test_event_vote_idempotent(db_session, multi_tenant):
    tenant, host, v1, _v2, _v3 = multi_tenant
    created = await create_event(
        db_session,
        str(tenant.id),
        title="RSVP",
        requester_member_id=str(host.id),
    )
    eid = created["data"]["event_id"]

    first = await event_vote(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(v1.id)
    )
    second = await event_vote(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(v1.id)
    )
    assert first["success"] and second["success"]
    # Idempotent — same vote_id
    assert first["data"]["vote_id"] == second["data"]["vote_id"]


@pytest.mark.asyncio
async def test_event_close_voting_requires_host(db_session, multi_tenant):
    tenant, host, v1, _v2, _v3 = multi_tenant
    created = await create_event(
        db_session,
        str(tenant.id),
        title="Close Me",
        requester_member_id=str(host.id),
    )
    eid = created["data"]["event_id"]
    with pytest.raises(ValueError, match="Only the host"):
        await event_close_voting(
            db_session,
            str(tenant.id),
            event_id=eid,
            requester_member_id=str(v1.id),
        )

    closed = await event_close_voting(
        db_session,
        str(tenant.id),
        event_id=eid,
        requester_member_id=str(host.id),
    )
    assert closed["success"] is True
    assert closed["data"]["status"] == "voting_closed"


@pytest.mark.asyncio
async def test_event_convert_host_pays_all(db_session, multi_tenant):
    tenant, host, v1, v2, _v3 = multi_tenant
    created = await create_event(
        db_session,
        str(tenant.id),
        title="Host pays",
        requester_member_id=str(host.id),
    )
    eid = created["data"]["event_id"]
    await event_vote(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(v1.id)
    )
    await event_vote(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(v2.id)
    )
    await event_close_voting(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(host.id)
    )

    result = await event_convert(
        db_session,
        str(tenant.id),
        event_id=eid,
        paid_by_member_id=str(host.id),
        category="booking",
        total_amount=500000,
        split_type="host_pays_all",
        requester_member_id=str(host.id),
    )
    assert result["success"] is True
    assert result["data"]["voter_count"] == 2
    # host_pays_all leaves the payer as the only share holder, so the
    # expense closes immediately (same rule as the web app).
    assert result["data"]["status"] == "closed"
    assert result["data"]["total_amount"] == 500000

    # The conversion is persisted: the event is converted and links its expense.
    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.models.event import Event

    cash_out = await db_session.get(CashOut, uuid.UUID(result["data"]["cash_out_id"]))
    assert cash_out is not None
    assert cash_out.status == "closed"
    event = await db_session.get(Event, uuid.UUID(eid))
    assert event.status == "converted"
    assert event.cash_out_id == cash_out.id
    assert event.converted_at is not None


@pytest.mark.asyncio
async def test_event_convert_equal_split_payload(db_session, multi_tenant):
    tenant, host, v1, v2, _v3 = multi_tenant
    created = await create_event(
        db_session,
        str(tenant.id),
        title="Equal",
        requester_member_id=str(host.id),
    )
    eid = created["data"]["event_id"]
    await event_vote(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(v1.id)
    )
    await event_vote(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(v2.id)
    )
    await event_close_voting(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(host.id)
    )

    result = await event_convert(
        db_session,
        str(tenant.id),
        event_id=eid,
        paid_by_member_id=str(v1.id),
        category="ministop",
        total_amount=300000,
        split_type="equal",
        requester_member_id=str(host.id),
    )
    assert result["success"] is True
    data = result["data"]
    assert data["total_amount"] == 300000
    assert data["category"] == "ministop"
    assert data["voter_count"] == 2

    # Voters split the expense equally: one 150,000 share each.
    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit

    cash_out_id = uuid.UUID(data["cash_out_id"])
    line_item = (
        await db_session.execute(
            select(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out_id)
        )
    ).scalar_one()
    splits = list(
        (
            await db_session.execute(
                select(CashOutLineSplit).where(
                    CashOutLineSplit.cash_out_line_item_id == line_item.id
                )
            )
        )
        .scalars()
        .all()
    )
    assert {split.member_id: split.share_amount for split in splits} == {
        v1.id: 150000,
        v2.id: 150000,
    }
    cash_out = await db_session.get(CashOut, cash_out_id)
    assert cash_out.paid_by == v1.id


@pytest.mark.asyncio
async def test_event_convert_resolves_payer_by_name(db_session, multi_tenant):
    tenant, host, v1, v2, _v3 = multi_tenant
    created = await create_event(
        db_session,
        str(tenant.id),
        title="Payer by name",
        requester_member_id=str(host.id),
    )
    eid = created["data"]["event_id"]
    await event_vote(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(v1.id)
    )
    await event_vote(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(v2.id)
    )
    await event_close_voting(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(host.id)
    )

    result = await event_convert(
        db_session,
        str(tenant.id),
        event_id=eid,
        paid_by_member_id="Host",
        category="booking",
        total_amount=250000,
        split_type="host_pays_all",
        requester_member_id=str(host.id),
    )

    assert result["success"] is True
    from courtpay_mcp.models.event import Event

    event = await db_session.get(Event, uuid.UUID(eid))
    assert event.host_paid_by_member_id == host.id


@pytest.mark.asyncio
async def test_event_convert_rejects_wrong_status(db_session, multi_tenant):
    tenant, host, _v1, _v2, _v3 = multi_tenant
    created = await create_event(
        db_session,
        str(tenant.id),
        title="Not closed",
        requester_member_id=str(host.id),
    )
    eid = created["data"]["event_id"]
    with pytest.raises(ValueError, match="voting_closed"):
        await event_convert(
            db_session,
            str(tenant.id),
            event_id=eid,
            paid_by_member_id=str(host.id),
            category="booking",
            total_amount=100000,
            split_type="equal",
            requester_member_id=str(host.id),
        )


@pytest.mark.asyncio
async def test_event_convert_percentage_math_invalid(db_session, multi_tenant):
    tenant, host, v1, _v2, _v3 = multi_tenant
    created = await create_event(
        db_session,
        str(tenant.id),
        title="Bad pct",
        requester_member_id=str(host.id),
    )
    eid = created["data"]["event_id"]
    await event_vote(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(v1.id)
    )
    await event_close_voting(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(host.id)
    )
    with pytest.raises(ValueError, match="percentages sum"):
        await event_convert(
            db_session,
            str(tenant.id),
            event_id=eid,
            paid_by_member_id=str(host.id),
            category="booking",
            total_amount=100000,
            split_type="percentage",
            percentages={str(host.id): 50, str(v1.id): 30},  # 80 != 100
            requester_member_id=str(host.id),
        )


@pytest.mark.asyncio
async def test_list_events_status_filter(db_session, multi_tenant):
    tenant, host, _v1, _v2, _v3 = multi_tenant
    await create_event(
        db_session,
        str(tenant.id),
        title="Filter open",
        requester_member_id=str(host.id),
    )
    closed = await create_event(
        db_session,
        str(tenant.id),
        title="Filter closed",
        requester_member_id=str(host.id),
    )
    await event_close_voting(
        db_session,
        str(tenant.id),
        event_id=closed["data"]["event_id"],
        requester_member_id=str(host.id),
    )
    result = await list_events(db_session, str(tenant.id), status_filter="open")
    titles = [e["title"] for e in result["data"]["events"]]
    assert titles == ["Filter open"]


@pytest.mark.asyncio
async def test_get_or_create_share_token_auto_mints(db_session, host_tenant):
    """Admin can get the token; auto-mints a UUID on first call."""
    tenant, host = host_tenant
    assert tenant.share_token is None  # fixture starts fresh

    result = await get_or_create_share_token(
        db_session, str(tenant.id), requester_member_id=str(host.id)
    )
    assert result["success"] is True
    token_str = result["data"]["share_token"]
    assert uuid.UUID(token_str)  # valid UUID
    assert result["data"]["rotated"] is True  # first mint = rotated=True

    # Idempotent: second call returns same token without rotating.
    result2 = await get_or_create_share_token(
        db_session, str(tenant.id), requester_member_id=str(host.id)
    )
    assert result2["data"]["share_token"] == token_str
    assert result2["data"]["rotated"] is False


@pytest.mark.asyncio
async def test_get_or_create_share_token_rejects_non_admin(db_session, multi_tenant):
    """Non-admin members cannot manage the share token."""
    tenant, _host, v1, _v2, _v3 = multi_tenant

    with pytest.raises(ValueError, match="Only admins"):
        await get_or_create_share_token(
            db_session, str(tenant.id), requester_member_id=str(v1.id)
        )


@pytest.mark.asyncio
async def test_rotate_share_token_invalidates_old(db_session, host_tenant):
    """Rotating mints a fresh UUID; old one is no longer current."""
    tenant, host = host_tenant

    first = await get_or_create_share_token(
        db_session, str(tenant.id), requester_member_id=str(host.id)
    )
    old = uuid.UUID(first["data"]["share_token"])

    second = await get_or_create_share_token(
        db_session,
        str(tenant.id),
        rotate=True,
        requester_member_id=str(host.id),
    )
    new = uuid.UUID(second["data"]["share_token"])

    assert old != new
    assert second["data"]["rotated"] is True


@pytest.mark.asyncio
async def test_event_convert_refuses_shares_the_repository_rejects(
    db_session, multi_tenant
):
    """The event route persists through CashOutRepo, so the repo gate fires.

    Only the share math is replaced: the conversion otherwise runs its real
    authorization, validation and persistence path, and must leave no expense
    behind when the shares over-allocate the total.
    """
    from unittest.mock import patch

    from sqlalchemy import func

    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.models.event import Event

    tenant, host, v1, v2, _v3 = multi_tenant
    created = await create_event(
        db_session,
        str(tenant.id),
        title="Over-allocated",
        requester_member_id=str(host.id),
    )
    eid = created["data"]["event_id"]
    await event_vote(db_session, str(tenant.id), event_id=eid, requester_member_id=str(v1.id))
    await event_vote(db_session, str(tenant.id), event_id=eid, requester_member_id=str(v2.id))
    await event_close_voting(
        db_session, str(tenant.id), event_id=eid, requester_member_id=str(host.id)
    )

    oversized = {str(host.id): 400000, str(v1.id): 400000}
    with patch(
        "courtpay_mcp.tools.event_tools._build_conversion_shares",
        return_value=oversized,
    ):
        with pytest.raises(ValueError, match="more than the line amount"):
            await event_convert(
                db_session,
                str(tenant.id),
                event_id=eid,
                paid_by_member_id=str(host.id),
                category="booking",
                total_amount=500000,
                split_type="equal",
                requester_member_id=str(host.id),
            )

    count = await db_session.execute(select(func.count()).select_from(CashOut))
    assert count.scalar_one() == 0
    event = await db_session.get(Event, uuid.UUID(eid))
    assert event.status != "converted"
