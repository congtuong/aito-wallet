"""SePay's delivery contract, as the provider sees it on the wire.

SePay counts a webhook as delivered only for HTTP 200/201 with the body
*exactly* ``{"success": true}``; anything else — including a 200 whose body
was wrapped in our own envelope — is a failure and is retried. These tests use
``raw_json`` (bypassing the suite's envelope-aware ``Response.json``) so the
transport shape is what is asserted.

The other half of the contract is idempotency: SePay retries, lets admins
replay successful deliveries, and two webhooks may point at one endpoint.
"""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.payment import PaymentWebhook
from courtpay.models.user import User
from courtpay.shared.repository import SQLAlchemyRepository
from tests.conftest import raw_json, register_user_via_api


def _headers(secret: str) -> dict[str, str]:
    return {"Authorization": f"Apikey {secret}"}


async def _secret(db_session: AsyncSession, user_id: uuid.UUID) -> str:
    user = await SQLAlchemyRepository(User, db_session).get_by_id(user_id)
    assert user is not None and user.webhook_secret is not None
    return user.webhook_secret


def _documented_payload(transaction_id: int = 92704) -> dict:
    """The payload shape from SePay's current documentation, verbatim."""
    return {
        "id": transaction_id,
        "gateway": "Vietcombank",
        "transactionDate": "2024-07-02 11:08:33",
        "accountNumber": "1017588888",
        "subAccount": "",
        "code": "SEVN63DC8E5C",
        "content": "SEVN63DC8E5C chuyen tien",
        "transferType": "in",
        "description": "NGUYEN VAN A chuyen tien",
        "transferAmount": 5000000,
        "accumulated": 105000000,
        "referenceCode": "FT24012345678",
    }


async def _register(async_client: AsyncClient, email: str, monkeypatch) -> tuple[uuid.UUID, dict[str, str]]:
    body = await register_user_via_api(
        async_client, email=email, name="SePay Court", password="Pass123!", monkeypatch=monkeypatch
    )
    return uuid.UUID(body["user_id"]), {}


@pytest.mark.asyncio
async def test_acknowledgement_is_exactly_success_true(async_client, db_session, monkeypatch):
    user_id, _ = await _register(async_client, "ack@example.com", monkeypatch)
    secret = await _secret(db_session, user_id)

    response = await async_client.post(
        f"/api/webhooks/sepay/{user_id}",
        headers=_headers(secret),
        json=_documented_payload(),
    )

    assert response.status_code == 200
    assert raw_json(response) == {"success": True}


@pytest.mark.asyncio
async def test_current_payload_fields_are_accepted(async_client, db_session, monkeypatch):
    user_id, _ = await _register(async_client, "fields@example.com", monkeypatch)
    secret = await _secret(db_session, user_id)

    response = await async_client.post(
        f"/api/webhooks/sepay/{user_id}",
        headers=_headers(secret),
        json=_documented_payload(transaction_id=92705),
    )
    assert response.status_code == 200

    webhooks = (
        await db_session.execute(
            select(PaymentWebhook).where(
                PaymentWebhook.provider_transaction_id == "92705"
            )
        )
    ).scalars().all()
    assert len(webhooks) == 1
    webhook = webhooks[0]
    assert webhook.user_id == user_id
    assert webhook.parsed_payload["amount"] == 5000000
    assert webhook.parsed_payload["code"] == "SEVN63DC8E5C"
    # The whole documented payload, unknowns included, is kept for audit.
    assert webhook.raw_payload["accumulated"] == 105000000
    assert webhook.raw_payload["referenceCode"] == "FT24012345678"
    assert webhook.raw_payload["subAccount"] == ""


@pytest.mark.asyncio
async def test_urlencoded_delivery_is_accepted(async_client, db_session, monkeypatch):
    """SePay lets the merchant pick the content type."""
    user_id, _ = await _register(async_client, "form@example.com", monkeypatch)
    secret = await _secret(db_session, user_id)

    response = await async_client.post(
        f"/api/webhooks/sepay/{user_id}",
        headers=_headers(secret),
        data={
            "id": "92706",
            "transferAmount": "150000",
            "transferType": "in",
            "content": "SEO PAY",
            "description": "form delivery",
        },
    )

    assert response.status_code == 200
    assert raw_json(response) == {"success": True}
    stored = (
        await db_session.execute(
            select(PaymentWebhook).where(
                PaymentWebhook.provider_transaction_id == "92706"
            )
        )
    ).scalars().all()
    assert len(stored) == 1
    assert stored[0].parsed_payload["amount"] == 150000


@pytest.mark.asyncio
async def test_multipart_delivery_is_accepted(async_client, db_session, monkeypatch):
    user_id, _ = await _register(async_client, "multipart@example.com", monkeypatch)
    secret = await _secret(db_session, user_id)

    response = await async_client.post(
        f"/api/webhooks/sepay/{user_id}",
        headers=_headers(secret),
        files={"id": (None, "92707"), "transferAmount": (None, "200000"),
               "transferType": (None, "in"), "content": (None, "multipart")},
    )

    assert response.status_code == 200
    assert raw_json(response) == {"success": True}


@pytest.mark.asyncio
async def test_money_out_is_acknowledged_and_never_retried(async_client, db_session, monkeypatch):
    """An ``out`` transfer is not ours to apply, but it must not fail forever."""
    user_id, _ = await _register(async_client, "out@example.com", monkeypatch)
    secret = await _secret(db_session, user_id)
    payload = _documented_payload(transaction_id=92708)
    payload["transferType"] = "out"

    for _ in range(2):  # the provider retries anything that is not a success
        response = await async_client.post(
            f"/api/webhooks/sepay/{user_id}", headers=_headers(secret), json=payload
        )
        assert response.status_code == 200
        assert raw_json(response) == {"success": True}

    stored = (
        await db_session.execute(
            select(PaymentWebhook).where(
                PaymentWebhook.provider_transaction_id == "92708"
            )
        )
    ).scalars().all()
    assert len(stored) == 1
    assert stored[0].status == "ignored"


@pytest.mark.asyncio
async def test_replay_is_idempotent_and_acknowledged(async_client, db_session, monkeypatch):
    user_id, _ = await _register(async_client, "replay@example.com", monkeypatch)
    secret = await _secret(db_session, user_id)
    payload = _documented_payload(transaction_id=92709)

    for _ in range(3):
        response = await async_client.post(
            f"/api/webhooks/sepay/{user_id}", headers=_headers(secret), json=payload
        )
        assert response.status_code == 200
        assert raw_json(response) == {"success": True}

    stored = (
        await db_session.execute(
            select(PaymentWebhook).where(
                PaymentWebhook.provider_transaction_id == "92709"
            )
        )
    ).scalars().all()
    assert len(stored) == 1


@pytest.mark.asyncio
async def test_concurrent_delivery_backs_out_of_the_duplicate(
    async_client, db_session, monkeypatch
):
    """Two simultaneous deliveries: the loser of the race takes the winner's row."""
    from courtpay.services.payments.payment_webhooks import PaymentWebhooksMixin
    from courtpay.services.payments.sepay import SePayParser
    from courtpay.services.payments.service import PaymentService

    user_id, _ = await _register(async_client, "race@example.com", monkeypatch)
    secret = await _secret(db_session, user_id)
    payload = _documented_payload(transaction_id=92710)

    first = await async_client.post(
        f"/api/webhooks/sepay/{user_id}", headers=_headers(secret), json=payload
    )
    assert raw_json(first) == {"success": True}

    service = PaymentService(db_session, SePayParser())
    original = PaymentWebhooksMixin._find_webhook_by_transaction_id
    calls = {"n": 0}

    async def loses_the_precheck(self, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return None  # the racing request saw no row yet
        return await original(self, *args, **kwargs)

    monkeypatch.setattr(
        PaymentWebhooksMixin, "_find_webhook_by_transaction_id", loses_the_precheck
    )

    webhook = await service.process_webhook(
        user_id, "sepay", payload, auth_header=f"Apikey {secret}"
    )

    assert webhook.provider_transaction_id == "92710"
    stored = (
        await db_session.execute(
            select(PaymentWebhook).where(
                PaymentWebhook.provider_transaction_id == "92710"
            )
        )
    ).scalars().all()
    assert len(stored) == 1


@pytest.mark.asyncio
async def test_two_merchants_may_share_a_transaction_id(async_client, db_session, monkeypatch):
    """Ids are unique per SePay account; two merchants both get #92704."""
    first_user, _ = await _register(async_client, "merchant-a@example.com", monkeypatch)
    second_user, _ = await _register(async_client, "merchant-b@example.com", monkeypatch)

    for user_id in (first_user, second_user):
        response = await async_client.post(
            f"/api/webhooks/sepay/{user_id}",
            headers=_headers(await _secret(db_session, user_id)),
            json=_documented_payload(transaction_id=92704),
        )
        assert response.status_code == 200
        assert raw_json(response) == {"success": True}

    stored = (
        await db_session.execute(
            select(PaymentWebhook).where(
                PaymentWebhook.provider_transaction_id == "92704"
            )
        )
    ).scalars().all()
    assert {row.user_id for row in stored} == {first_user, second_user}
