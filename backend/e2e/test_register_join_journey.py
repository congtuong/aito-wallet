"""Journey 3 — registering with a share token joins the shared tenant.

Proves the two-step registration over HTTP: request a verification code,
read it out of the container logs, claim it with the tenant's share
token, and end up as a member of that tenant. The second case proves a
pre-seeded ghost member with the same phone number is merged into the
new account instead of duplicated.
"""

from __future__ import annotations

import uuid
from typing import Callable

import httpx

from e2e.support import LiveDatabase, Seeder, count_members_for_user, member_row

PASSWORD = "e2e-register-password"  # pragma: allowlist secret
GHOST_PHONE = "+84912345678"
REGISTER_PHONE = "0912345678"  # same number, local VN format


def _send_code(api_client: httpx.Client, email: str) -> None:
    response = api_client.post(
        "/api/auth/register/send-code",
        json={"email": email, "name": "E2E Register"},
    )
    assert response.status_code == 202, response.text


def _verify_code(
    api_client: httpx.Client,
    *,
    email: str,
    code: str,
    share_token: str,
    tenant_id: str,
    phone: str | None = None,
) -> httpx.Response:
    return api_client.post(
        "/api/auth/register/verify-code",
        json={
            "email": email,
            "code": code,
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "name": "E2E Register",
            "phone": phone,
            "share_token": share_token,
            "tenant_id": tenant_id,
        },
    )


def test_register_with_share_token_joins_the_tenant(
    api_client: httpx.Client,
    seeder: Seeder,
    database: LiveDatabase,
    code_reader: Callable[[str], str],
) -> None:
    tenant = seeder.create_tenant(label="register")
    email = f"e2e-register-{uuid.uuid4().hex[:12]}@example.com"

    _send_code(api_client, email)
    code = code_reader(email)

    response = _verify_code(
        api_client,
        email=email,
        code=code,
        share_token=tenant.share_token,
        tenant_id=tenant.tenant_id,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["email"] == email
    assert body["tenant_id"] == tenant.tenant_id
    assert body["member_id"]

    # The tenant membership is persisted, not just echoed back.
    row = member_row(database, body["member_id"])
    assert row is not None
    assert row["tenant_id"] == tenant.tenant_id
    assert row["user_id"] == body["user_id"]
    assert row["archived_at"] is None
    assert count_members_for_user(database, tenant.tenant_id, body["user_id"]) == 1

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    tenants = api_client.get("/api/tenants", headers=headers)
    assert tenants.status_code == 200, tenants.text
    listed = tenants.json()
    assert [item["id"] for item in listed] == [tenant.tenant_id]


def test_register_merges_ghost_member_with_the_same_phone(
    api_client: httpx.Client,
    seeder: Seeder,
    database: LiveDatabase,
    code_reader: Callable[[str], str],
) -> None:
    tenant = seeder.create_tenant(label="merge")
    ghost = seeder.add_ghost(
        tenant.tenant_id,
        name="Ghost Same Phone",
        pin="123456",
        phone=GHOST_PHONE,
    )
    email = f"e2e-merge-{uuid.uuid4().hex[:12]}@example.com"

    _send_code(api_client, email)
    code = code_reader(email)

    response = _verify_code(
        api_client,
        email=email,
        code=code,
        share_token=tenant.share_token,
        tenant_id=tenant.tenant_id,
        phone=REGISTER_PHONE,
    )
    assert response.status_code == 200, response.text
    body = response.json()

    # The pre-seeded ghost row was linked to the new user — no duplicate
    # member row was created for the same phone number.
    row = member_row(database, ghost.member_id)
    assert row is not None
    assert row["user_id"] == body["user_id"]
    assert row["pin_hash"] is None
    assert count_members_for_user(database, tenant.tenant_id, body["user_id"]) == 1
    assert body["member_id"] == ghost.member_id
