"""Journey 4 — an admin PIN reset invalidates the outstanding session.

Proves that rotating a ghost member's PIN bumps the member's auth
version, that the already-issued ghost token is rejected afterwards, and
that the new PIN opens a fresh session.
"""

from __future__ import annotations

import httpx

from e2e.support import LiveDatabase, Seeder, member_row

GHOST_PIN = "123456"


def test_admin_pin_reset_invalidates_the_outstanding_ghost_session(
    api_client: httpx.Client,
    seeder: Seeder,
    database: LiveDatabase,
) -> None:
    tenant = seeder.create_tenant(label="reset")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Reset")

    login = api_client.post(
        "/api/auth/ghost-login",
        json={
            "share_token": tenant.share_token,
            "member_id": ghost.member_id,
            "pin": GHOST_PIN,
        },
    )
    assert login.status_code == 200, login.text
    ghost_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert api_client.get("/api/auth/me", headers=ghost_headers).status_code == 200

    admin_login = api_client.post(
        "/api/auth/login",
        json={
            "email": tenant.admin_email,
            "password": tenant.admin_password,
        },
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    reset = api_client.post(
        f"/api/tenants/{tenant.tenant_id}/members/{ghost.member_id}/reset-pin",
        headers=admin_headers,
    )
    assert reset.status_code == 200, reset.text
    reset_body = reset.json()
    assert reset_body["member_id"] == ghost.member_id
    new_pin = reset_body["pin"]
    assert len(new_pin) == 6
    assert new_pin.isdigit()

    row = member_row(database, ghost.member_id)
    assert row is not None
    assert row["auth_version"] == 1

    # The token minted before the reset is no longer accepted.
    stale = api_client.get("/api/auth/me", headers=ghost_headers)
    assert stale.status_code == 401, stale.text
    assert stale.json()["detail"] == "Member session invalidated"

    # The new PIN opens a new session.
    relogin = api_client.post(
        "/api/auth/ghost-login",
        json={
            "share_token": tenant.share_token,
            "member_id": ghost.member_id,
            "pin": new_pin,
        },
    )
    assert relogin.status_code == 200, relogin.text
    fresh_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    me = api_client.get("/api/auth/me", headers=fresh_headers)
    assert me.status_code == 200, me.text
    assert me.json()["is_ghost"] is True
    assert me.json()["member_id"] == ghost.member_id
