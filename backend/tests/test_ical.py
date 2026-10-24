"""Tests for iCal feed + share_token."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from icalendar import Calendar
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.event import Event
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.shared.dependencies import get_tenant_member


async def _make_tenant_with_admin_and_events(db: AsyncSession):
    tenant = Tenant(
        name="Court A",
        invite_code=f"ICA{uuid.uuid4().hex[:6]}",
        share_token=uuid.uuid4(),
    )
    db.add(tenant)
    await db.flush()

    admin = TenantMember(
        tenant_id=tenant.id,
        name="Admin",
        role="owner",
    )
    member = TenantMember(
        tenant_id=tenant.id,
        name="Member",
        role="member",
    )
    db.add_all([admin, member])
    await db.flush()

    base = datetime(2030, 1, 15, 10, 0, tzinfo=timezone.utc)
    ev_open = Event(
        tenant_id=tenant.id,
        title="Open match",
        description="Friendly",
        start_time=base,
        end_time=base.replace(hour=12),
        location="Court 1",
        created_by_member_id=admin.id,
        status="open",
    )
    ev_closed = Event(
        tenant_id=tenant.id,
        title="Closed soon",
        start_time=base.replace(day=16, hour=10),
        end_time=base.replace(day=16, hour=12),
        created_by_member_id=admin.id,
        status="voting_closed",
    )
    ev_converted = Event(
        tenant_id=tenant.id,
        title="Done",
        start_time=base.replace(day=17, hour=10),
        end_time=base.replace(day=17, hour=12),
        created_by_member_id=admin.id,
        status="converted",
    )
    ev_cancelled = Event(
        tenant_id=tenant.id,
        title="Cancelled",
        start_time=base.replace(day=18, hour=10),
        end_time=base.replace(day=18, hour=12),
        created_by_member_id=admin.id,
        status="cancelled",
    )
    db.add_all([ev_open, ev_closed, ev_converted, ev_cancelled])
    await db.flush()

    return tenant, admin, member, [ev_open, ev_closed, ev_converted, ev_cancelled]


@pytest.mark.asyncio
async def test_get_events_feed_returns_text_calendar(
    db_session: AsyncSession, async_client: AsyncClient
):
    tenant, *_ = await _make_tenant_with_admin_and_events(db_session)
    resp = await async_client.get(
        f"/api/tenants/{tenant.id}/events.ics",
        params={"token": str(tenant.share_token)},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/calendar")


@pytest.mark.asyncio
async def test_get_events_feed_excludes_cancelled(
    db_session: AsyncSession, async_client: AsyncClient
):
    tenant, *_ = await _make_tenant_with_admin_and_events(db_session)
    resp = await async_client.get(
        f"/api/tenants/{tenant.id}/events.ics",
        params={"token": str(tenant.share_token)},
    )
    assert resp.status_code == 200
    cal = Calendar.from_ical(resp.content)
    vevents = [c for c in cal.walk("VEVENT")]
    summaries = {str(c.get("summary")) for c in vevents}
    assert "Cancelled" not in summaries
    assert {"Open match", "Closed soon", "Done"} <= summaries


@pytest.mark.asyncio
async def test_get_events_feed_missing_token_422(
    db_session: AsyncSession, async_client: AsyncClient
):
    tenant, *_ = await _make_tenant_with_admin_and_events(db_session)
    resp = await async_client.get(f"/api/tenants/{tenant.id}/events.ics")
    assert resp.status_code == 422  # missing required query param


@pytest.mark.asyncio
async def test_get_events_feed_bad_token_401(
    db_session: AsyncSession, async_client: AsyncClient
):
    tenant, *_ = await _make_tenant_with_admin_and_events(db_session)
    resp = await async_client.get(
        f"/api/tenants/{tenant.id}/events.ics",
        params={"token": "not-a-uuid"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_events_feed_wrong_token_401(
    db_session: AsyncSession, async_client: AsyncClient
):
    tenant, *_ = await _make_tenant_with_admin_and_events(db_session)
    resp = await async_client.get(
        f"/api/tenants/{tenant.id}/events.ics",
        params={"token": str(uuid.uuid4())},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_events_feed_vevent_shape(
    db_session: AsyncSession, async_client: AsyncClient
):
    tenant, *_ = await _make_tenant_with_admin_and_events(db_session)
    resp = await async_client.get(
        f"/api/tenants/{tenant.id}/events.ics",
        params={"token": str(tenant.share_token)},
    )
    cal = Calendar.from_ical(resp.content)
    vevents = {str(c.get("summary")): c for c in cal.walk("VEVENT")}
    sample = vevents["Open match"]
    uid_str = str(sample.get("uid"))
    assert uid_str.endswith("@courtpay.local")
    assert uuid.UUID(uid_str.split("@")[0])  # parses as uuid
    assert sample.get("location") == "Court 1"
    assert sample.get("description") == "Friendly"
    assert sample.get("dtstart").dt.year == 2030
    assert sample.get("dtend").dt.year == 2030


@pytest.mark.asyncio
async def test_get_share_token_requires_admin(
    db_session: AsyncSession, async_client: AsyncClient
):
    from courtpay.main import app

    tenant, _admin, member, _ = await _make_tenant_with_admin_and_events(db_session)

    async def override_member(tenant_id: uuid.UUID):
        return member

    app.dependency_overrides[get_tenant_member] = override_member
    try:
        resp = await async_client.get(f"/api/tenants/{tenant.id}/share-token")
        assert resp.status_code == 403
    finally:
        app.dependency_overrides.pop(get_tenant_member, None)


@pytest.mark.asyncio
async def test_rotate_share_token_invalidates_old(
    db_session: AsyncSession, async_client: AsyncClient
):
    from courtpay.main import app

    tenant, admin, _, _ = await _make_tenant_with_admin_and_events(db_session)
    old_token = tenant.share_token

    async def override_member(tenant_id: uuid.UUID):
        return admin

    app.dependency_overrides[get_tenant_member] = override_member
    try:
        resp = await async_client.post(f"/api/tenants/{tenant.id}/share-token/rotate")
        assert resp.status_code == 200
        new_token = resp.json()["share_token"]
        assert uuid.UUID(new_token) != old_token

        old_resp = await async_client.get(
            f"/api/tenants/{tenant.id}/events.ics",
            params={"token": str(old_token)},
        )
        new_resp = await async_client.get(
            f"/api/tenants/{tenant.id}/events.ics",
            params={"token": new_token},
        )
        assert old_resp.status_code == 401
        assert new_resp.status_code == 200
    finally:
        app.dependency_overrides.pop(get_tenant_member, None)


@pytest.mark.asyncio
async def test_rotate_share_token_non_admin_403(
    db_session: AsyncSession, async_client: AsyncClient
):
    from courtpay.main import app

    tenant, _admin, member, _ = await _make_tenant_with_admin_and_events(db_session)

    async def override_member(tenant_id: uuid.UUID):
        return member

    app.dependency_overrides[get_tenant_member] = override_member
    try:
        resp = await async_client.post(f"/api/tenants/{tenant.id}/share-token/rotate")
        assert resp.status_code == 403
    finally:
        app.dependency_overrides.pop(get_tenant_member, None)


@pytest.mark.asyncio
async def test_empty_tenant_returns_valid_calendar(
    db_session: AsyncSession, async_client: AsyncClient
):
    tenant = Tenant(
        name="Empty",
        invite_code=f"EMPTY{uuid.uuid4().hex[:6]}",
        share_token=uuid.uuid4(),
    )
    db_session.add(tenant)
    await db_session.flush()

    resp = await async_client.get(
        f"/api/tenants/{tenant.id}/events.ics",
        params={"token": str(tenant.share_token)},
    )
    assert resp.status_code == 200
    cal = Calendar.from_ical(resp.content)
    vevents = list(cal.walk("VEVENT"))
    assert vevents == []
