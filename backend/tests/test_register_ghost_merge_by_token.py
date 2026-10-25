"""The PIN sign-in's token hands the member's row over to the new account.

A member who signs in at the group's shared link receives an access token
that names them. That token is the proof they are the member the portal
identified, and it is what lets the registration take over their row —
including a row with **no phone on file**, which the phone match cannot
find. The legacy per-member links are exactly those rows.

Covers:

- a phone-less ghost row is linked when the registration carries the
  token, and the row picks up the account's phone;
- a token for a member of another tenant links nothing;
- a token that is not a ghost token links nothing.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import create_token
from courtpay.auth.password import hash_password
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.shared.repository import SQLAlchemyRepository


def _ghost_token(member_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    """The access token the shared-link PIN sign-in mints for a ghost."""
    return create_token(
        str(member_id),
        extra_payload={
            "tenant_id": str(tenant_id),
            "member_id": str(member_id),
            "member_auth_version": 0,
            "ghost": True,
        },
    )


async def _tenant_with_phone_less_ghost(db_session: AsyncSession):
    """A tenant with one ghost row that carries no phone."""
    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    tenant = await tenant_repo.create(
        name="Legacy Club",
        invite_code=uuid.uuid4().hex[:11],
        share_token=uuid.uuid4().hex,
    )
    ghost = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Old Timer",
        role="guest",
        phone=None,
        pin_hash=hash_password("111111"),
        auth_version=0,
    )
    db_session.add(ghost)
    await db_session.commit()
    await db_session.refresh(ghost)
    return tenant, ghost


@pytest.mark.asyncio
async def test_the_token_hands_a_phone_less_row_to_the_new_account(
    db_session: AsyncSession, async_client, monkeypatch
):
    """The member's own row is the one linked — no duplicate beside it."""
    from tests.conftest import register_user_via_api

    tenant, ghost = await _tenant_with_phone_less_ghost(db_session)

    body = await register_user_via_api(
        async_client,
        email=f"legacy-{uuid.uuid4().hex[:6]}@example.com",
        phone="+84955556666",
        name="Old Timer",
        share_token=str(tenant.share_token),
        tenant_id=str(tenant.id),
        ghost_token=_ghost_token(ghost.id, tenant.id),
        monkeypatch=monkeypatch,
    )

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    linked = await member_repo.get_by_id(ghost.id)
    assert linked is not None
    assert str(linked.user_id) == body["user_id"]
    assert linked.pin_hash is None
    assert linked.pin_disabled_at is None
    assert linked.auth_version == 1
    # The row now carries the account's number — it is how the member is
    # identified at the shared link from then on.
    assert linked.phone == "+84955556666"

    # And no second row was created for the same person.
    rows = await member_repo.get_all(tenant_id=tenant.id)
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_a_token_for_another_tenant_links_nothing(
    db_session: AsyncSession, async_client, monkeypatch
):
    """A member's token cannot take over a row in a different group."""
    from tests.conftest import register_user_via_api

    tenant, _ = await _tenant_with_phone_less_ghost(db_session)
    _, other_ghost = await _tenant_with_phone_less_ghost(db_session)

    # The token names a member of another tenant. Their row is not in the
    # tenant being joined, so there is nothing to take over.
    token = _ghost_token(other_ghost.id, other_ghost.tenant_id)

    await register_user_via_api(
        async_client,
        email=f"cross-{uuid.uuid4().hex[:6]}@example.com",
        phone="+84955556677",
        name="Cross Tenant",
        share_token=str(tenant.share_token),
        tenant_id=str(tenant.id),
        ghost_token=token,
        monkeypatch=monkeypatch,
    )

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    untouched = await member_repo.get_by_id(other_ghost.id)
    assert untouched is not None
    assert untouched.user_id is None
    assert untouched.pin_hash is not None


@pytest.mark.asyncio
async def test_a_token_that_is_not_a_ghost_token_links_nothing(
    db_session: AsyncSession, async_client, monkeypatch
):
    """A real account's token is not a claim on any member row."""
    from tests.conftest import register_user_via_api

    tenant, ghost = await _tenant_with_phone_less_ghost(db_session)

    # A normal access token — a signed token, but not a ghost's.
    token = create_token(
        str(uuid.uuid4()),
        extra_payload={"tenant_id": str(tenant.id), "member_id": str(ghost.id)},
    )

    await register_user_via_api(
        async_client,
        email=f"real-{uuid.uuid4().hex[:6]}@example.com",
        phone="+84955556688",
        name="Real Account",
        share_token=str(tenant.share_token),
        tenant_id=str(tenant.id),
        ghost_token=token,
        monkeypatch=monkeypatch,
    )

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    untouched = await member_repo.get_by_id(ghost.id)
    assert untouched is not None
    assert untouched.user_id is None
    assert untouched.pin_hash is not None
