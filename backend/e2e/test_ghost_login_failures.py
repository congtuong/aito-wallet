"""Journey 2 — failed ghost logins are refused with the right error code.

Every sub-case uses its own member so the attempts of one case never
interfere with another.
"""

from __future__ import annotations

import httpx

from e2e.support import (
    LiveDatabase,
    Seeder,
    ghost_login_outcomes,
    lock_member,
    member_row,
)

GHOST_PIN = "123456"
WRONG_PIN = "999999"


def _login(
    api_client: httpx.Client,
    share_token: str,
    member_id: str,
    pin: str,
    client_ip: str | None = None,
) -> httpx.Response:
    """POST a PIN login.

    ``client_ip`` is sent as ``X-Forwarded-For`` — the header nginx sets
    for real traffic. The API only believes it when the peer is a trusted
    proxy, which the container network is.
    """
    headers = {"X-Forwarded-For": client_ip} if client_ip else None
    return api_client.post(
        "/api/auth/ghost-login",
        json={
            "share_token": share_token,
            "member_id": member_id,
            "pin": pin,
        },
        headers=headers,
    )


def test_wrong_pin_is_rejected_with_invalid_pin(
    api_client: httpx.Client,
    seeder: Seeder,
    database: LiveDatabase,
) -> None:
    tenant = seeder.create_tenant(label="wrong-pin")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Wrong Pin")

    response = _login(api_client, tenant.share_token, ghost.member_id, WRONG_PIN)
    assert response.status_code == 401, response.text
    assert response.json()["detail"] == "invalid_pin"

    # The attempt has to leave a trace even though the request failed.
    assert ghost_login_outcomes(database, ghost.member_id) == ["invalid_pin"]


def test_repeated_wrong_pins_are_rate_limited(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    """Five wrong PINs in the window, the sixth one is rate limited.

    The window lives in the shared cache, so it carries over between
    requests — that is what makes the limit real.
    """
    tenant = seeder.create_tenant(label="rate-limit")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Rate Limited")

    for _ in range(5):
        response = _login(api_client, tenant.share_token, ghost.member_id, WRONG_PIN)
        assert response.status_code == 401, response.text
        assert response.json()["detail"] == "invalid_pin"

    # The sixth attempt in the window trips the limiter.
    response = _login(api_client, tenant.share_token, ghost.member_id, WRONG_PIN)
    assert response.status_code == 429, response.text
    assert response.json()["detail"] == "rate_limited"


def test_ten_wrong_pins_from_one_client_stay_rate_limited(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    """Ten wrong PINs from one client end at 429, not at the lockout.

    The 15-minute limit is keyed per (member, ip) and the 24-hour lockout
    per member, so a single client trips the limit first.
    """
    tenant = seeder.create_tenant(label="lockout")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Locked")

    for _ in range(10):
        response = _login(api_client, tenant.share_token, ghost.member_id, WRONG_PIN)

    assert response.status_code == 429, response.text
    assert response.json()["detail"] == "rate_limited"


def test_wrong_pins_from_distinct_addresses_lock_the_member(
    api_client: httpx.Client,
    seeder: Seeder,
    database: LiveDatabase,
) -> None:
    """Ten wrong PINs from ten different client addresses lock the member.

    Each address gets its own 15-minute window, so the per-member lockout
    is what trips. This only works when the API reads the real client
    address from ``X-Forwarded-For`` instead of the proxy's address.
    """
    tenant = seeder.create_tenant(label="lockout-multi-ip")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Locked Multi IP")

    for index in range(9):
        response = _login(
            api_client,
            tenant.share_token,
            ghost.member_id,
            WRONG_PIN,
            client_ip=f"198.51.100.{index + 1}",
        )
        assert response.status_code == 401, response.text
        assert response.json()["detail"] == "invalid_pin"

    # The tenth wrong attempt trips the per-member lockout.
    response = _login(
        api_client,
        tenant.share_token,
        ghost.member_id,
        WRONG_PIN,
        client_ip="198.51.100.10",
    )
    assert response.status_code == 423, response.text
    assert response.json()["detail"] == "locked"

    row = member_row(database, ghost.member_id)
    assert row is not None
    assert row["pin_disabled_at"] is not None


def test_locked_member_cannot_log_in(
    api_client: httpx.Client,
    seeder: Seeder,
    database: LiveDatabase,
) -> None:
    """A member whose PIN was disabled is refused with 423 ``locked``.

    The lockout counter itself cannot be reached over HTTP (see the
    xfail markers above), so the locked state is seeded directly and the
    API branch is exercised through a real login attempt.
    """
    tenant = seeder.create_tenant(label="locked")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Disabled")
    lock_member(database, ghost.member_id)

    response = _login(api_client, tenant.share_token, ghost.member_id, GHOST_PIN)
    assert response.status_code == 423, response.text
    assert response.json()["detail"] == "locked"


def test_archived_member_cannot_log_in(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    tenant = seeder.create_tenant(label="archived")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Archived", archived=True)

    response = _login(api_client, tenant.share_token, ghost.member_id, GHOST_PIN)
    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "archived"


def test_member_without_pin_cannot_log_in(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    tenant = seeder.create_tenant(label="no-pin")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost No Pin", pin=None)

    response = _login(api_client, tenant.share_token, ghost.member_id, GHOST_PIN)
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "pin_required"


def test_foreign_share_token_is_rejected(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    tenant = seeder.create_tenant(label="token-owner")
    foreign = seeder.create_tenant(label="token-foreign")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Foreign Token")

    response = _login(api_client, foreign.share_token, ghost.member_id, GHOST_PIN)
    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "invalid_share_token"


def test_wrong_pin_does_not_leak_share_token_state(
    api_client: httpx.Client,
    seeder: Seeder,
) -> None:
    """A wrong PIN must report ``invalid_pin`` even with a foreign token."""
    tenant = seeder.create_tenant(label="leak-owner")
    foreign = seeder.create_tenant(label="leak-foreign")
    ghost = seeder.add_ghost(tenant.tenant_id, name="Ghost Leak")

    response = _login(api_client, foreign.share_token, ghost.member_id, WRONG_PIN)
    assert response.status_code == 401, response.text
    assert response.json()["detail"] == "invalid_pin"
