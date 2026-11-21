"""Tests for the events router and service lifecycle (post-ghost-deprecation).

Ghost vote path is gone. Multi-voter scenarios build a single host plus
``n`` additional real-User members via ``TenantService.join`` and vote
from each logged-in account.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import create_token
from courtpay.models.event import EventVote
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.services.tenants.service import TenantService
from courtpay.shared.repository import SQLAlchemyRepository


async def _join_member(
    db: AsyncSession, tenant: Tenant, *, name: str, phone: str
) -> tuple[User, TenantMember]:
    """Create a real User, register them, and join the tenant. Returns (user, member)."""
    from datetime import datetime, timezone

    user_repo = SQLAlchemyRepository(User, db)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email=f"join-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name=name,
        # Mark verified so write-path tests clear the gate.
        email_verified_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    user.phone = phone
    await db.flush()
    member = await TenantService(db).join(user.id, tenant.invite_code)
    return user, member


async def _make_tenant_with_members(
    db: AsyncSession, *, n: int
) -> tuple[uuid.UUID, list[TenantMember], TenantMember]:
    """Create a tenant with `n` real-User members; return (tenant_id, members, host)."""
    from datetime import datetime, timezone

    user_repo = SQLAlchemyRepository(User, db)
    host_user = await user_repo.create(
        id=uuid.uuid4(),
        email=f"host-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="Host",
        email_verified_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    host_user.phone = "+84900000001"
    await db.flush()

    tenant = await TenantService(db).create(host_user.id, "Events Tenant")
    host_member = (
        await SQLAlchemyRepository(TenantMember, db).get_all(
            tenant_id=tenant.id, user_id=host_user.id
        )
    )[0]

    members = [host_member]
    for i in range(n - 1):
        _, m = await _join_member(db, tenant, name=f"M{i}", phone=f"+8491{i:07d}")
        members.append(m)
    return tenant.id, members, host_member


def auth_headers_for(member: TenantMember) -> dict:
    """Mint auth headers for a member that has a real user_id."""
    if member.user_id is None:
        raise ValueError("Member has no user_id; cannot mint headers")
    token = create_token(
        user_id=str(member.user_id),
        extra_payload={
            "member_id": str(member.id),
            "tenant_id": str(member.tenant_id),
        },
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
class TestEventLifecycle:
    async def test_create_event(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        response = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=auth_headers,
            json={
                "title": "Saturday badminton",
                "description": "Court 4 + shuttles",
                "start_time": "2026-10-04T10:00:00Z",
                "end_time": "2026-10-04T13:00:00Z",
                "location": "Court 4",
            },
        )
        if response.status_code != 201:
            print(f"FAIL: status={response.status_code}, body={response.text}")
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Saturday badminton"
        assert data["status"] == "open"
        assert data["vote_count"] == 0
        assert data["is_joined"] is False
        assert data["created_by_member_id"] == str(admin_member.id)
        assert data["created_by_name"] == admin_member.name

    async def test_create_event_notifies_other_members(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        from courtpay.models.notification import Notification

        tenant_id, members, host = await _make_tenant_with_members(db_session, n=3)
        response = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=auth_headers_for(host),
            json={
                "title": "Saturday badminton",
                "start_time": "2026-10-04T10:00:00Z",
                "location": "Court 4",
            },
        )
        assert response.status_code == 201
        event_id = response.json()["id"]

        rows = (
            (
                await db_session.execute(
                    select(Notification).where(
                        Notification.type == "event_created",
                        Notification.tenant_id == tenant_id,
                    )
                )
            )
            .scalars()
            .all()
        )
        # Every member except the creator hears about the new event.
        assert {row.member_id for row in rows} == {m.id for m in members[1:]}
        assert host.id not in {row.member_id for row in rows}
        for row in rows:
            assert row.title == "Sự kiện mới: Saturday badminton"
            assert "Court 4" in row.message
            assert row.notif_metadata["event_id"] == event_id
            assert row.notif_metadata["links"] == {
                "app": f"/t/{tenant_id}/events",
                "share": f"/t/{tenant_id}/share/events/{event_id}",
            }

    async def test_notify_resends_reminder_to_other_members(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        from courtpay.models.notification import Notification

        tenant_id, members, host = await _make_tenant_with_members(db_session, n=3)
        ghost = TenantMember(
            tenant_id=tenant_id, name="Ghost", role="member", balance=0
        )
        db_session.add(ghost)
        await db_session.flush()

        created = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=auth_headers_for(host),
            json={"title": "Reminder night", "location": "Court 2"},
        )
        event_id = created.json()["id"]

        # A plain member cannot nudge the tenant.
        forbidden = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/notify",
            headers=auth_headers_for(members[1]),
        )
        assert forbidden.status_code == 403

        response = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/notify",
            headers=auth_headers_for(host),
        )
        assert response.status_code == 200
        # Tests run without SMTP or a Telegram token: the reminder is queued
        # in-app for all three, and the external channels are honestly 0.
        assert response.json() == {
            "notified": 3,
            "in_app": 3,
            "telegram": 0,
            "email": 0,
        }

        rows = (
            (
                await db_session.execute(
                    select(Notification).where(
                        Notification.type == "event_reminder",
                        Notification.tenant_id == tenant_id,
                    )
                )
            )
            .scalars()
            .all()
        )
        assert {row.member_id for row in rows} == {
            *(m.id for m in members[1:]),
            ghost.id,
        }
        vote_url = f"/api/tenants/{tenant_id}/events/{event_id}/vote"
        rsvp_actions = [
            {
                "id": "join",
                "label": "Tham gia",
                "url": vote_url,
                "method": "POST",
                "variant": "primary",
                "payload": {"vote_kind": "yes"},
            },
            {
                "id": "decline",
                "label": "Không tham gia",
                "url": vote_url,
                "method": "POST",
                "variant": "outline",
                "payload": {"vote_kind": "no"},
            },
        ]
        for row in rows:
            assert row.title == "Nhắc lịch: Reminder night"
            assert "Court 2" in row.message
            assert row.notif_metadata["links"] == {
                "app": f"/t/{tenant_id}/events",
                "share": f"/t/{tenant_id}/share/events/{event_id}",
            }
            if row.member_id == ghost.id:
                # Ghosts have no account, so the vote routes would 403.
                assert "actions" not in row.notif_metadata
            else:
                assert row.notif_metadata["actions"] == rsvp_actions

        # The emitted actions must actually work, including Decline: it has
        # to record a "no" RSVP, not retract the row (DELETE 404s the first
        # time and never shows up in the roster).
        voter_headers = auth_headers_for(members[1])
        joined = await client.post(
            vote_url, headers=voter_headers, json={"vote_kind": "yes"}
        )
        assert joined.status_code == 201
        assert joined.json()["vote_kind"] == "yes"
        declined = await client.post(
            vote_url, headers=voter_headers, json={"vote_kind": "no"}
        )
        assert declined.status_code == 201
        assert declined.json()["vote_kind"] == "no"

    async def test_notify_recipient_sees_in_app_notification(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        tenant_id, members, host = await _make_tenant_with_members(db_session, n=2)
        created = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=auth_headers_for(host),
            json={"title": "Inbox night"},
        )
        event_id = created.json()["id"]
        sent = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/notify",
            headers=auth_headers_for(host),
        )
        assert sent.status_code == 200

        inbox = await client.get(
            "/api/notifications/me", headers=auth_headers_for(members[1])
        )
        assert inbox.status_code == 200
        types = [item["type"] for item in inbox.json()["items"]]
        assert "event_created" in types
        assert "event_reminder" in types

    async def test_notify_counts_email_when_smtp_and_account_allow(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
        monkeypatch,
    ):
        from courtpay.config import settings

        monkeypatch.setattr(settings, "EMAIL_ENABLED", True)
        monkeypatch.setattr(settings, "SMTP_HOST", "smtp.test")

        tenant_id, members, host = await _make_tenant_with_members(db_session, n=2)
        created = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=auth_headers_for(host),
            json={"title": "Email night"},
        )
        event_id = created.json()["id"]
        sent = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/notify",
            headers=auth_headers_for(host),
        )
        assert sent.status_code == 200
        body = sent.json()
        assert body["notified"] == 1
        # The recipient has a verified account with an email and the default
        # notify_email=true, so the email channel is queued; the worker, not
        # this endpoint, performs the delivery.
        assert body["email"] == 1

    async def test_notify_closed_event_has_no_rsvp_buttons(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        from courtpay.models.notification import Notification

        tenant_id, members, host = await _make_tenant_with_members(db_session, n=2)
        created = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=auth_headers_for(host),
            json={"title": "Closed night"},
        )
        event_id = created.json()["id"]
        closed = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/close-voting",
            headers=auth_headers_for(host),
        )
        assert closed.status_code == 200

        sent = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/notify",
            headers=auth_headers_for(host),
        )
        assert sent.status_code == 200

        rows = (
            (
                await db_session.execute(
                    select(Notification).where(
                        Notification.type == "event_reminder",
                        Notification.tenant_id == tenant_id,
                    )
                )
            )
            .scalars()
            .all()
        )
        assert {row.member_id for row in rows} == {members[1].id}
        for row in rows:
            assert row.notif_metadata["event_status"] == "voting_closed"
            # The vote route rejects a closed event; sending buttons would
            # only produce a 409 for the reader.
            assert "actions" not in row.notif_metadata

    async def test_host_records_rsvp_for_a_member_who_did_not_vote(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        tenant_id, members, host = await _make_tenant_with_members(db_session, n=2)
        created = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=auth_headers_for(host),
            json={"title": "Fill the roster"},
        )
        event_id = created.json()["id"]
        target = members[1]

        # A plain member cannot answer for someone else — not even for an
        # event they created themselves: hosting is not staff authority.
        own_event = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=auth_headers_for(target),
            json={"title": "Self-hosted"},
        )
        assert own_event.status_code == 201
        forbidden = await client.post(
            f"/api/tenants/{tenant_id}/events/{own_event.json()['id']}/votes",
            headers=auth_headers_for(target),
            json={"member_id": str(host.id), "vote_kind": "yes"},
        )
        assert forbidden.status_code == 403

        # Same for a non-creator member on someone else's event.
        forbidden_member = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/votes",
            headers=auth_headers_for(target),
            json={"member_id": str(target.id), "vote_kind": "yes"},
        )
        assert forbidden_member.status_code == 403

        response = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/votes",
            headers=auth_headers_for(host),
            json={"member_id": str(target.id), "vote_kind": "no"},
        )
        assert response.status_code == 201
        body = response.json()
        assert body["voter_member_id"] == str(target.id)
        assert body["vote_kind"] == "no"

        detail = await client.get(
            f"/api/tenants/{tenant_id}/events/{event_id}",
            headers=auth_headers_for(host),
        )
        votes = detail.json()["votes"]
        assert [(v["voter_member_id"], v["vote_kind"]) for v in votes] == [
            (str(target.id), "no")
        ]

        # A member's own answer is never overwritten.
        again = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/votes",
            headers=auth_headers_for(host),
            json={"member_id": str(target.id), "vote_kind": "yes"},
        )
        assert again.status_code == 409

        closed = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/close-voting",
            headers=auth_headers_for(host),
        )
        assert closed.status_code == 200
        after_close = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/votes",
            headers=auth_headers_for(host),
            json={"member_id": str(host.id), "vote_kind": "yes"},
        )
        assert after_close.status_code == 409

    async def test_staff_removes_a_member_rsvp(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        tenant_id, members, host = await _make_tenant_with_members(db_session, n=2)
        created = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=auth_headers_for(host),
            json={"title": "Change of plans"},
        )
        event_id = created.json()["id"]
        target = members[1]

        voted = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/vote",
            headers=auth_headers_for(target),
            json={"vote_kind": "yes"},
        )
        assert voted.status_code == 201

        # A plain member hosting their own event still cannot clear someone
        # else's answer: hosting is not staff authority.
        own_event = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=auth_headers_for(target),
            json={"title": "Self-hosted"},
        )
        own_event_id = own_event.json()["id"]
        host_vote = await client.post(
            f"/api/tenants/{tenant_id}/events/{own_event_id}/vote",
            headers=auth_headers_for(host),
            json={"vote_kind": "yes"},
        )
        assert host_vote.status_code == 201
        forbidden = await client.delete(
            f"/api/tenants/{tenant_id}/events/{own_event_id}/votes/{host.id}",
            headers=auth_headers_for(target),
        )
        assert forbidden.status_code == 403

        removed = await client.delete(
            f"/api/tenants/{tenant_id}/events/{event_id}/votes/{target.id}",
            headers=auth_headers_for(host),
        )
        assert removed.status_code == 204

        detail = await client.get(
            f"/api/tenants/{tenant_id}/events/{event_id}",
            headers=auth_headers_for(host),
        )
        assert detail.json()["votes"] == []

        roster = await client.get(
            f"/api/tenants/{tenant_id}/events/{event_id}/members",
            headers=auth_headers_for(host),
        )
        target_row = next(
            row
            for row in roster.json()["members"]
            if row["member_id"] == str(target.id)
        )
        assert target_row["vote_kind"] is None

        # Already removed.
        again = await client.delete(
            f"/api/tenants/{tenant_id}/events/{event_id}/votes/{target.id}",
            headers=auth_headers_for(host),
        )
        assert again.status_code == 404

        # The roster is frozen once voting closes.
        reseated = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/vote",
            headers=auth_headers_for(target),
            json={"vote_kind": "yes"},
        )
        assert reseated.status_code == 201
        closed = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/close-voting",
            headers=auth_headers_for(host),
        )
        assert closed.status_code == 200
        after_close = await client.delete(
            f"/api/tenants/{tenant_id}/events/{event_id}/votes/{target.id}",
            headers=auth_headers_for(host),
        )
        assert after_close.status_code == 409

    async def test_list_events_paginates(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        for i in range(5):
            await client.post(
                f"/api/tenants/{test_tenant.id}/events",
                headers=auth_headers,
                json={"title": f"Event {i}"},
            )
        resp = await client.get(
            f"/api/tenants/{test_tenant.id}/events?page=1&page_size=2",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 5
        assert body["page_size"] == 2
        assert len(body["items"]) == 2

    async def test_get_event_includes_votes(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        tenant_id, members, host = await _make_tenant_with_members(db_session, n=3)
        host_headers = auth_headers_for(host)
        voter_headers = auth_headers_for(members[1])
        voter2_headers = auth_headers_for(members[2])

        create = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=host_headers,
            json={"title": "Tournament"},
        )
        event_id = create.json()["id"]

        await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/vote",
            headers=host_headers,
        )
        await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/vote",
            headers=voter_headers,
        )
        await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/vote",
            headers=voter2_headers,
        )

        resp = await client.get(
            f"/api/tenants/{tenant_id}/events/{event_id}",
            headers=host_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["vote_count"] == 3
        assert len(body["votes"]) == 3
        # Ghost vote is gone; the voter_kind field is no longer in the
        # response schema. Every vote is implicitly from a logged-in member.

    async def test_close_voting_changes_status(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=auth_headers,
            json={"title": "Close test"},
        )
        event_id = create.json()["id"]
        resp = await client.post(
            f"/api/tenants/{test_tenant.id}/events/{event_id}/close-voting",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "voting_closed"
        assert body["voting_closed_at"] is not None

    async def test_vote_idempotent(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=auth_headers,
            json={"title": "Idempotent"},
        )
        event_id = create.json()["id"]
        r1 = await client.post(
            f"/api/tenants/{test_tenant.id}/events/{event_id}/vote",
            headers=auth_headers,
        )
        r2 = await client.post(
            f"/api/tenants/{test_tenant.id}/events/{event_id}/vote",
            headers=auth_headers,
        )
        assert r1.status_code == 201
        assert r2.status_code == 201
        assert r1.json()["id"] == r2.json()["id"]

    async def test_retract_vote(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=auth_headers,
            json={"title": "Retract"},
        )
        event_id = create.json()["id"]
        await client.post(
            f"/api/tenants/{test_tenant.id}/events/{event_id}/vote",
            headers=auth_headers,
        )
        ret = await client.delete(
            f"/api/tenants/{test_tenant.id}/events/{event_id}/vote",
            headers=auth_headers,
        )
        assert ret.status_code == 204
        get = await client.get(
            f"/api/tenants/{test_tenant.id}/events/{event_id}",
            headers=auth_headers,
        )
        assert get.json()["vote_count"] == 0

    async def test_vote_after_close_returns_409(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_tenant: Tenant,
        admin_member: TenantMember,
    ):
        create = await client.post(
            f"/api/tenants/{test_tenant.id}/events",
            headers=auth_headers,
            json={"title": "Closed vote"},
        )
        event_id = create.json()["id"]
        await client.post(
            f"/api/tenants/{test_tenant.id}/events/{event_id}/close-voting",
            headers=auth_headers,
        )
        resp = await client.post(
            f"/api/tenants/{test_tenant.id}/events/{event_id}/vote",
            headers=auth_headers,
        )
        assert resp.status_code == 409

    async def test_convert_with_equal_split(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        """Host + 2 voter members → equal split: 2 transfers of 100000 each."""
        tenant_id, members, host = await _make_tenant_with_members(db_session, n=3)
        host_headers = auth_headers_for(host)
        headers_list = [auth_headers_for(m) for m in members]

        create = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=host_headers,
            json={"title": "Equal split"},
        )
        assert create.status_code == 201
        event_id = create.json()["id"]

        for h in headers_list:
            r = await client.post(
                f"/api/tenants/{tenant_id}/events/{event_id}/vote",
                headers=h,
            )
            assert r.status_code == 201

        close = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/close-voting",
            headers=host_headers,
        )
        assert close.status_code == 200

        resp = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/convert",
            headers=host_headers,
            json={
                "paid_by_member_id": str(host.id),
                "total_amount": 300000,
                "split_type": "equal",
                "line_item_description": "Court + shuttles",
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["event"]["status"] == "converted"
        cash_out_id = uuid.UUID(body["cash_out_id"])

        # A converted expense follows the same approval gate: the voters
        # approve before the close path creates the settlement transfers.
        # 3 participants → strict majority is 2; the third is already closed.
        for h in headers_list[:2]:
            approved = await client.post(
                f"/api/tenants/{tenant_id}/cash-outs/{cash_out_id}/approve",
                headers=h,
            )
            assert approved.status_code == 200, approved.text

        transfers = (
            (
                await db_session.execute(
                    select(Transfer).where(Transfer.cash_out_id == cash_out_id)
                )
            )
            .scalars()
            .all()
        )
        # 3 voters, host paid. Host's own share does not become a transfer → 2 transfers.
        assert len(transfers) == 2
        assert sum(t.amount for t in transfers) == 200000

    async def test_convert_with_line_items_uses_normal_cash_out_shape(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        """The event sheet submits ordinary line items, including zero shares."""
        tenant_id, members, host = await _make_tenant_with_members(db_session, n=4)
        host_headers = auth_headers_for(host)
        headers_list = [auth_headers_for(m) for m in members]

        create = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=host_headers,
            json={"title": "Line-item event"},
        )
        assert create.status_code == 201, create.text
        event_id = create.json()["id"]
        for h in headers_list:
            assert (
                await client.post(
                    f"/api/tenants/{tenant_id}/events/{event_id}/vote", headers=h
                )
            ).status_code == 201
        assert (
            await client.post(
                f"/api/tenants/{tenant_id}/events/{event_id}/close-voting",
                headers=host_headers,
            )
        ).status_code == 200

        participant_ids = [str(m.id) for m in members]
        custom = {
            participant_ids[0]: 100000,
            participant_ids[1]: 200000,
            participant_ids[2]: 0,
            participant_ids[3]: 0,
        }
        resp = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/convert",
            headers=host_headers,
            json={
                "paid_by_member_id": str(host.id),
                "title": "Court + shuttles",
                "category": "booking",
                "line_items": [
                    {
                        "description": "Court + shuttles",
                        "quantity": 1,
                        "unit_price": 300000,
                        "discount_amount": 0,
                        "split_type": "custom",
                        "participant_ids": participant_ids,
                        "custom_amounts": custom,
                    }
                ],
            },
        )
        assert resp.status_code == 200, resp.text
        cash_out_id = resp.json()["cash_out_id"]

        detail = await client.get(
            f"/api/tenants/{tenant_id}/cash-outs/{cash_out_id}",
            headers=host_headers,
        )
        assert detail.status_code == 200, detail.text
        cash_out = detail.json()
        assert cash_out["total_amount"] == 300000
        assert cash_out["paid_by"] == str(host.id)
        assert len(cash_out["line_items"]) == 1
        shares = {
            split["member_id"]: split["share_amount"]
            for split in cash_out["line_items"][0]["splits"]
        }
        assert shares[participant_ids[2]] == 0
        assert shares[participant_ids[3]] == 0
        assert sum(shares.values()) == 300000

    async def test_convert_with_host_pays_all(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        tenant_id, members, host = await _make_tenant_with_members(db_session, n=1)
        host_headers = auth_headers_for(host)

        create = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=host_headers,
            json={"title": "Host pays"},
        )
        event_id = create.json()["id"]
        await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/vote",
            headers=host_headers,
        )
        await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/close-voting",
            headers=host_headers,
        )
        resp = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/convert",
            headers=host_headers,
            json={
                "paid_by_member_id": str(host.id),
                "total_amount": 500000,
                "split_type": "host_pays_all",
            },
        )
        assert resp.status_code == 200, resp.text
        cash_out_id = uuid.UUID(resp.json()["cash_out_id"])
        transfers = (
            (
                await db_session.execute(
                    select(Transfer).where(Transfer.cash_out_id == cash_out_id)
                )
            )
            .scalars()
            .all()
        )
        assert len(transfers) == 0

    async def test_convert_with_custom_split_sum_mismatch(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        """Custom split amounts that don't sum to total_amount must 422."""
        tenant_id, members, host = await _make_tenant_with_members(db_session, n=3)
        host_headers = auth_headers_for(host)
        headers_list = [auth_headers_for(m) for m in members]

        create = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=host_headers,
            json={"title": "Custom mismatch"},
        )
        event_id = create.json()["id"]
        for h in headers_list:
            await client.post(
                f"/api/tenants/{tenant_id}/events/{event_id}/vote",
                headers=h,
            )
        await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/close-voting",
            headers=host_headers,
        )

        voter_ids = sorted(
            {
                v.voter_member_id
                for v in (
                    await db_session.execute(
                        select(EventVote).where(
                            EventVote.event_id == uuid.UUID(event_id)
                        )
                    )
                )
                .scalars()
                .all()
            }
        )
        custom_amounts = {str(v): 100000 for v in voter_ids}  # sum != total
        resp = await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/convert",
            headers=host_headers,
            json={
                "paid_by_member_id": str(host.id),
                "total_amount": 500000,
                "split_type": "custom",
                "custom_amounts": custom_amounts,
            },
        )
        assert resp.status_code == 422, resp.text

    async def test_delete_converted_event_returns_409(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        tenant_id, members, host = await _make_tenant_with_members(db_session, n=1)
        host_headers = auth_headers_for(host)

        create = await client.post(
            f"/api/tenants/{tenant_id}/events",
            headers=host_headers,
            json={"title": "To convert then delete"},
        )
        event_id = create.json()["id"]
        await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/vote",
            headers=host_headers,
        )
        await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/close-voting",
            headers=host_headers,
        )
        await client.post(
            f"/api/tenants/{tenant_id}/events/{event_id}/convert",
            headers=host_headers,
            json={
                "paid_by_member_id": str(host.id),
                "total_amount": 100000,
                "split_type": "host_pays_all",
            },
        )
        delete = await client.delete(
            f"/api/tenants/{tenant_id}/events/{event_id}",
            headers=host_headers,
        )
        assert delete.status_code == 409


@pytest.mark.asyncio
class TestServiceUnitChecks:
    """Service-layer checks that don't fit the API flow."""

    async def test_non_host_cannot_close_voting(self, db_session: AsyncSession):
        from courtpay.services.events.service import EventService

        tenant_id, members, host = await _make_tenant_with_members(db_session, n=2)
        other = members[1]
        svc = EventService(db_session)
        event = await svc.create(
            tenant_id=tenant_id,
            created_by_member=host,
            payload=type(
                "P",
                (),
                {
                    "title": "x",
                    "description": None,
                    "start_time": None,
                    "end_time": None,
                    "location": None,
                },
            )(),
        )
        await db_session.flush()
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            await svc.close_voting(event_id=event.id, requester_member=other)
        assert exc.value.status_code == 403

    async def test_non_host_cannot_delete(self, db_session: AsyncSession):
        from courtpay.services.events.service import EventService

        tenant_id, members, host = await _make_tenant_with_members(db_session, n=2)
        other = members[1]
        svc = EventService(db_session)
        event = await svc.create(
            tenant_id=tenant_id,
            created_by_member=host,
            payload=type(
                "P",
                (),
                {
                    "title": "x",
                    "description": None,
                    "start_time": None,
                    "end_time": None,
                    "location": None,
                },
            )(),
        )
        await db_session.flush()
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            await svc.delete(event_id=event.id, requester_member=other)
        assert exc.value.status_code == 403


class TestConvertSplitValidation:
    """Negative split inputs must 422, not reach the split arithmetic."""

    @staticmethod
    def _payload(**overrides):
        from courtpay.schemas.event import EventConvertRequest

        data = {
            "paid_by_member_id": uuid.uuid4(),
            "total_amount": 100_000,
            "split_type": "custom",
        }
        data.update(overrides)
        return EventConvertRequest(**data)

    def test_negative_custom_amounts_are_rejected(self):
        from fastapi import HTTPException

        from courtpay.services.events.conversion import _validate_split_math

        voter_ids = [uuid.uuid4(), uuid.uuid4()]
        payload = self._payload(
            custom_amounts={str(voter_ids[0]): 150_000, str(voter_ids[1]): -50_000}
        )

        with pytest.raises(HTTPException) as exc:
            _validate_split_math(payload, voter_ids)
        assert exc.value.status_code == 422
        assert "negative" in exc.value.detail

    def test_negative_percentages_are_rejected(self):
        from fastapi import HTTPException

        from courtpay.services.events.conversion import _validate_split_math

        voter_ids = [uuid.uuid4(), uuid.uuid4()]
        payload = self._payload(
            split_type="percentage",
            percentages={str(voter_ids[0]): 150, str(voter_ids[1]): -50},
        )

        with pytest.raises(HTTPException) as exc:
            _validate_split_math(payload, voter_ids)
        assert exc.value.status_code == 422
        assert "negative" in exc.value.detail
