"""Journey — one link per group: a member signs in with their own code.

The group shares ONE portal link. Each member opens it, types their short
code and their PIN, and gets in. Proves over plain HTTP that:

- the phone signs a member in, and the session is member-scoped;
- the code is only good inside its own tenant;
- the group's guess budget holds across *different* members — the bound
  that one shared link needs;
- a legacy per-member link still works, because those links are already
  in group chats.
"""

from __future__ import annotations

import httpx

from e2e.support import Seeder

GHOST_PIN = "123456"


def _login_by_phone(
    api_client: httpx.Client,
    share_token: str,
    phone: str,
    pin: str,
) -> httpx.Response:
    """Sign in the way the shared link does: a phone and a PIN."""
    return api_client.post(
        "/api/auth/ghost-login",
        json={
            "share_token": share_token,
            "phone": phone,
            "pin": pin,
        },
    )


def test_a_member_signs_in_with_their_phone(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    tenant = seeder.create_tenant(label="code")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost One", pin=GHOST_PIN)

    login = _login_by_phone(api_client, tenant.share_token, ghost.phone, GHOST_PIN)
    assert login.status_code == 200, login.text
    body = login.json()
    assert body["access_token"]
    assert body["member_id"] == ghost.member_id
    assert body["tenant_id"] == tenant.tenant_id
    assert body["user_id"] is None

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    me = api_client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200, me.text
    assert me.json()["member_id"] == ghost.member_id


def test_a_code_from_another_tenant_does_not_work(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    """The code is only ever resolved inside the tenant the link names."""
    tenant_a = seeder.create_tenant(label="code-a")
    tenant_b = seeder.create_tenant(label="code-b")
    ghost_b = seeder.add_ghost(tenant_b.tenant_id, name="Ghost B", pin=GHOST_PIN)

    login = _login_by_phone(api_client, tenant_a.share_token, ghost_b.phone, GHOST_PIN)
    assert login.status_code == 401, login.text
    assert login.json()["detail"] == "invalid_pin"


def test_the_groups_guess_budget_holds_across_members(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    """Wrong PINs spread over several members still stop at the group
    budget. Without that bound, one shared link would let a caller try
    five PINs on every member of the group, and the only thing stopping
    the sweep would be how many members the group has."""
    tenant = seeder.create_tenant(label="budget")
    # The group budget is 20 wrong PINs per 15 minutes per client. Each
    # member's own window allows 5, so four members spend the group's
    # budget between them — and the fifth member has never failed.
    ghosts = [
        seeder.add_ghost(tenant.tenant_id, name=f"Ghost {i}", pin=GHOST_PIN)
        for i in range(5)
    ]

    for ghost in ghosts[:4]:
        for _ in range(5):
            login = _login_by_phone(
                api_client, tenant.share_token, ghost.phone, "000000"
            )
            assert login.status_code == 401, login.text
            assert login.json()["detail"] == "invalid_pin"

    # The group's budget is spent. The next attempt is refused even
    # though this member has never had a wrong PIN.
    login = _login_by_phone(api_client, tenant.share_token, ghosts[4].phone, "000000")
    assert login.status_code == 429, login.text
    assert login.json()["detail"] == "rate_limited"


def test_a_member_changes_their_own_pin_and_uses_the_new_one(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    """The PIN is the member's to change — and the new one is the one that works.

    Proves the whole loop over plain HTTP: sign in with the old PIN,
    change it, sign in with the new one, and the old one stops working.
    """
    tenant = seeder.create_tenant(label="pin-change")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Pin", pin=GHOST_PIN)

    login = _login_by_phone(api_client, tenant.share_token, ghost.phone, GHOST_PIN)
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Without the current PIN, the change is refused.
    refused = api_client.post(
        f"/api/tenants/{tenant.tenant_id}/members/me/pin",
        headers=headers,
        json={"pin": "654321"},
    )
    assert refused.status_code == 403, refused.text
    assert refused.json()["detail"] == "current_pin_required"

    # With it, the PIN is changed.
    changed = api_client.post(
        f"/api/tenants/{tenant.tenant_id}/members/me/pin",
        headers=headers,
        json={"pin": "654321", "current_pin": GHOST_PIN},
    )
    assert changed.status_code == 200, changed.text

    # The new PIN signs in; the old one no longer does.
    with_new = _login_by_phone(api_client, tenant.share_token, ghost.phone, "654321")
    assert with_new.status_code == 200, with_new.text
    with_old = _login_by_phone(api_client, tenant.share_token, ghost.phone, GHOST_PIN)
    assert with_old.status_code == 401, with_old.text
    assert with_old.json()["detail"] == "invalid_pin"


def test_a_legacy_per_member_link_still_signs_in(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    """Those links are already in group chats; they must not break."""
    tenant = seeder.create_tenant(label="legacy")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Legacy", pin=GHOST_PIN)

    login = api_client.post(
        "/api/auth/ghost-login",
        json={
            "share_token": tenant.share_token,
            "member_id": ghost.member_id,
            "pin": GHOST_PIN,
        },
    )
    assert login.status_code == 200, login.text
    assert login.json()["member_id"] == ghost.member_id


def test_an_unknown_phone_is_rejected_like_a_wrong_pin(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    """The two must be indistinguishable, or the code space can be walked."""
    tenant = seeder.create_tenant(label="unknown")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost", pin=GHOST_PIN)

    unknown = _login_by_phone(api_client, tenant.share_token, "NOSUCHCODE", GHOST_PIN)
    wrong = _login_by_phone(api_client, tenant.share_token, ghost.phone, "000000")

    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json()["detail"] == wrong.json()["detail"] == "invalid_pin"
