"""The ghost sign-in response carries what account creation needs.

After a member signs in at the group's shared link, the portal takes them
into account creation. To do that it needs two things the response must
carry: the phone the new account must have (so the backend links the ghost
row to it by the merge) and the member's name (to prefill). Without them
the portal would have to ask the member to type the phone a second time —
exactly the friction this flow exists to remove.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember

GOOD_PIN = "123456"


@pytest.mark.asyncio
async def test_the_sign_in_response_carries_the_member_name_and_phone(
    db_session: AsyncSession, db_override, async_client: AsyncClient, monkeypatch
):
    """The response names the member and the phone their account must carry."""
    from courtpay.auth.password import hash_password
    from courtpay.services.cache.service import InMemoryCacheService

    # The handler builds its own strict Redis cache; the unit tests swap it
    # for the in-memory one so the suite does not need a Redis server.
    monkeypatch.setattr(
        "courtpay.services.cache.service.RedisCacheService",
        lambda **_kwargs: InMemoryCacheService(),
    )

    tenant = Tenant(
        id=uuid.uuid4(),
        name=f"T-{uuid.uuid4().hex[:6]}",
        invite_code=uuid.uuid4().hex[:11],
        share_token=str(uuid.uuid4()),
    )
    db_session.add(tenant)
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Lan",
        phone="0912345678",
        role="guest",
        pin_hash=hash_password(GOOD_PIN),
        auth_version=0,
    )
    db_session.add(member)
    await db_session.commit()

    response = await async_client.post(
        "/api/auth/ghost-login",
        json={
            "share_token": str(tenant.share_token),
            "phone": "0912345678",
            "pin": GOOD_PIN,
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["member_name"] == "Lan"
    # The phone comes back in its stored form — the one the account must
    # carry, so the merge finds the ghost row.
    assert body["member_phone"] == "+84912345678"
    assert body["member_id"] == str(member.id)
    assert body["tenant_id"] == str(tenant.id)
