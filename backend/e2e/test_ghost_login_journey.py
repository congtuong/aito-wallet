"""Journey 1 — a ghost PIN login yields a working member-scoped session.

Proves over plain HTTP that a PIN-only member can log in with the
tenant's share token, that the resulting token identifies the member
(not a user row), that the session reaches member-scoped data, and that
the ghost refresh token can be exchanged for a fresh access token.
"""

from __future__ import annotations

import httpx

from e2e.support import Seeder

GHOST_PIN = "123456"


def _ghost_login(
    api_client: httpx.Client,
    share_token: str,
    member_id: str,
    pin: str,
) -> httpx.Response:
    return api_client.post(
        "/api/auth/ghost-login",
        json={
            "share_token": share_token,
            "member_id": member_id,
            "pin": pin,
        },
    )


def test_ghost_pin_login_grants_member_scoped_session(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    tenant = seeder.create_tenant(label="login")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost One", pin=GHOST_PIN)

    login = _ghost_login(api_client, tenant.share_token, ghost.member_id, GHOST_PIN)
    assert login.status_code == 200, login.text
    body = login.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["token"] == body["access_token"]
    assert body["member_id"] == ghost.member_id
    assert body["tenant_id"] == tenant.tenant_id
    # A ghost member has no ``users`` row, so the session carries no user.
    assert body["user_id"] is None

    headers = {"Authorization": f"Bearer {body['access_token']}"}

    me = api_client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200, me.text
    me_body = me.json()
    assert me_body["is_ghost"] is True
    assert me_body["email"] == ""
    assert me_body["member_id"] == ghost.member_id
    assert me_body["tenant_id"] == tenant.tenant_id
    assert me_body["name"] == "Ghost One"

    tenants = api_client.get("/api/tenants", headers=headers)
    assert tenants.status_code == 200, tenants.text
    tenant_list = tenants.json()
    assert len(tenant_list) == 1
    assert tenant_list[0]["id"] == tenant.tenant_id
    assert tenant_list[0]["name"] == tenant.name

    detail = api_client.get(f"/api/tenants/{tenant.tenant_id}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == tenant.tenant_id

    refreshed = api_client.post(
        "/api/auth/refresh", json={"refresh_token": body["refresh_token"]}
    )
    assert refreshed.status_code == 200, refreshed.text
    refreshed_body = refreshed.json()
    assert refreshed_body["access_token"]
    assert refreshed_body["refresh_token"]

    me_after_refresh = api_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {refreshed_body['access_token']}"},
    )
    assert me_after_refresh.status_code == 200, me_after_refresh.text
    assert me_after_refresh.json()["is_ghost"] is True
    assert me_after_refresh.json()["member_id"] == ghost.member_id

    # A member-scoped read endpoint — proves the session reaches data
    # that is filtered by the tenant member, not just the identity routes.
    events = api_client.get(f"/api/tenants/{tenant.tenant_id}/events", headers=headers)
    assert events.status_code == 200, events.text
