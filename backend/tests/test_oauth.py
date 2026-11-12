"""OAuth Google sign-in: VerificationService paths + router endpoints.

Service tests use ``db_session`` directly. Router tests use ``async_client``
+ ``monkeypatch`` on ``GoogleOAuthClient.exchange_code`` to stub the token
endpoint — we never hit the real OAuth service. The JWT-bearing parts of the
callback are covered by the existing ``register_user_via_api`` flow and the
helpers in ``conftest.py``.

Test matrix (mirrors plan/phase-5):

- test_register_or_login_oauth_existing_subject_returns_user
- test_register_or_login_oauth_existing_unverified_email_links_provider
- test_register_or_login_oauth_existing_verified_email_auto_links
- test_register_or_login_oauth_new_user_creates_password_null_row
- test_register_or_login_oauth_share_token_joins_tenant
- test_register_or_login_oauth_share_token_bad_pin_rolls_back
- test_oauth_login_redirect_constructs_google_authorize_url
- test_oauth_login_missing_client_id_returns_503
- test_oauth_callback_validates_state (missing + mismatch)
- test_oauth_callback_invalid_grant_returns_400
- test_oauth_callback_exchanges_code_and_returns_302
- test_oauth_callback_share_context_propagates_through_join
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.auth.oauth_client import (
    GoogleOAuthClient,
    OAuthExchangeError,
    OAuthNotConfiguredError,
)
from courtpay.services.auth.verification_service import VerificationService
from courtpay.shared.repository import SQLAlchemyRepository


# -------- Helpers --------


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


async def _seed_user(
    db_session: AsyncSession,
    *,
    email: str,
    auth_provider: str = "password",
    provider_subject: str | None = None,
    verified: bool = False,
    password_hash: str | None = "placeholder-hash",  # pragma: allowlist secret
) -> User:
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=password_hash,
        name="Seed",
        auth_provider=auth_provider,
        provider_subject=provider_subject,
        webhook_secret=secrets.token_urlsafe(24),
    )
    if verified:
        user.email_verified_at = _now()
    db_session.add(user)
    await db_session.flush()
    return user


def _make_jwt(payload: dict) -> str:
    """Return a syntactically-valid but unsigned JWT carrying ``payload``.

    Real Google JWTs are RS256-signed; we don't verify the signature here
    (see oauth_client._decode_jwt_claims for the trust-model rationale).
    """
    import base64
    import json

    def _b64(d: dict) -> str:
        raw = json.dumps(d, separators=(",", ":")).encode("utf-8")
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    return f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64(payload)}.fakesig"


# -------- Service: register_or_login_oauth paths --------


@pytest.mark.asyncio
async def test_register_or_login_oauth_existing_subject_returns_user(
    db_session: AsyncSession,
):
    """Path 1 — (auth_provider, provider_subject) match wins; verify timestamp frozen."""
    existing = await _seed_user(
        db_session,
        email="linked@example.com",
        auth_provider="google",
        provider_subject="sub-1",
        verified=True,
        password_hash=None,
    )
    existing.email_verified_at = _now() - timedelta(days=1)

    svc = VerificationService(db_session)
    user, join_result = await svc.register_or_login_oauth(
        provider="google",
        subject="sub-1",
        email="linked@example.com",
        name="Linked",
    )
    assert user.id == existing.id
    assert join_result.member_id is None
    assert join_result.tenant_id is None
    # email_verified_at untouched on path 1.
    assert user.email_verified_at == existing.email_verified_at


@pytest.mark.asyncio
async def test_register_or_login_oauth_existing_identity_confirms_legacy_unverified_row(
    db_session: AsyncSession,
):
    """Path 1 — an OAuth row stored before auto-verification gets confirmed.

    Google asserted the address on this very login, so leaving
    ``email_verified_at`` NULL made the account permanently "unverified"
    and login answered ``email_not_verified``.
    """
    existing = await _seed_user(
        db_session,
        email="legacy-oauth@example.com",
        auth_provider="google",
        provider_subject="sub-legacy",
        verified=False,
        password_hash=None,
    )
    # A registration code still pending: the cleanup job would delete the row.
    existing.email_verification_code_hash = "deadbeef"
    existing.email_verification_expires_at = _now() + timedelta(minutes=10)
    await db_session.flush()

    svc = VerificationService(db_session)
    user, _ = await svc.register_or_login_oauth(
        provider="google",
        subject="sub-legacy",
        email="legacy-oauth@example.com",
        name="Legacy",
    )

    assert user.id == existing.id
    assert user.email_verified_at is not None
    assert user.email_verification_code_hash is None
    assert user.email_verification_expires_at is None


@pytest.mark.asyncio
async def test_register_or_login_oauth_existing_unverified_email_links_provider(
    db_session: AsyncSession,
):
    """Path 2 — unverified row: link provider, mark verified, clear code cols."""
    existing = await _seed_user(
        db_session, email="unv@example.com", verified=False
    )
    svc = VerificationService(db_session)
    user, _ = await svc.register_or_login_oauth(
        provider="google",
        subject="sub-2",
        email="unv@example.com",
        name="Unverified",
    )
    assert user.id == existing.id
    assert user.auth_provider == "google"
    assert user.provider_subject == "sub-2"
    assert user.email_verified_at is not None
    # Verification code columns cleared so cleanup won't reap the now-OAuth row.
    assert user.email_verification_code_hash is None
    assert user.email_verification_expires_at is None


@pytest.mark.asyncio
async def test_register_or_login_oauth_existing_verified_email_auto_links(
    db_session: AsyncSession,
):
    """Path 2 — verified row: link provider without touching verified_at."""
    existing = await _seed_user(
        db_session, email="ver@example.com", verified=True
    )
    original_verified_at = existing.email_verified_at

    svc = VerificationService(db_session)
    user, _ = await svc.register_or_login_oauth(
        provider="google",
        subject="sub-2b",
        email="ver@example.com",
        name="Ver",
    )
    assert user.id == existing.id
    assert user.auth_provider == "google"
    assert user.provider_subject == "sub-2b"
    # Original verification timestamp preserved.
    assert user.email_verified_at == original_verified_at


@pytest.mark.asyncio
async def test_register_or_login_oauth_new_user_creates_password_null_row(
    db_session: AsyncSession,
):
    """Path 3 — fresh user, no password, provider-asserted verified."""
    svc = VerificationService(db_session)
    user, join_result = await svc.register_or_login_oauth(
        provider="google",
        subject="sub-3",
        email="fresh@example.com",
        name="Fresh",
    )
    assert user.id is not None
    assert user.password_hash is None
    assert user.auth_provider == "google"
    assert user.provider_subject == "sub-3"
    assert user.email_verified_at is not None
    assert join_result.member_id is None
    assert join_result.tenant_id is None


@pytest.mark.asyncio
async def test_register_or_login_oauth_share_token_joins_tenant(
    db_session: AsyncSession,
):
    """Share-context path attaches the new OAuth user to the tenant."""
    from courtpay.auth.password import hash_password

    tenant = Tenant(
        id=uuid.uuid4(),
        name="Share Club",
        invite_code=secrets.token_urlsafe(8),
        share_token=uuid.uuid4(),
        invite_pin=hash_password("123456"),  # pragma: allowlist secret
    )
    db_session.add(tenant)
    await db_session.flush()

    svc = VerificationService(db_session)
    user, join_result = await svc.register_or_login_oauth(
        provider="google",
        subject="sub-share",
        email="shared@example.com",
        name="Shared",
        share_token=str(tenant.share_token),
        tenant_id=tenant.id,
        pin="123456",  # pragma: allowlist secret
    )
    assert user.email == "shared@example.com"
    assert join_result.tenant_id == tenant.id
    assert join_result.member_id is not None
    member = await db_session.get(TenantMember, join_result.member_id)
    assert member is not None
    assert member.user_id == user.id
    assert member.tenant_id == tenant.id


@pytest.mark.asyncio
async def test_register_or_login_oauth_share_token_bad_pin_rolls_back(
    db_session: AsyncSession,
):
    """Bad PIN during OAuth share-flow rolls back the user-row insert."""
    from courtpay.auth.password import hash_password

    tenant = Tenant(
        id=uuid.uuid4(),
        name="Pin Club",
        invite_code=secrets.token_urlsafe(8),
        share_token=uuid.uuid4(),
        invite_pin=hash_password("111111"),  # pragma: allowlist secret
    )
    db_session.add(tenant)
    await db_session.flush()

    svc = VerificationService(db_session)
    with pytest.raises(ValueError, match="Invalid PIN"):
        await svc.register_or_login_oauth(
            provider="google",
            subject="sub-bad-pin",
            email="badpin@example.com",
            name="Bad Pin",
            share_token=str(tenant.share_token),
            tenant_id=tenant.id,
            pin="000000",  # pragma: allowlist secret
        )
    # No orphan user persisted.
    repo = SQLAlchemyRepository(User, db_session)
    assert await repo.get_all(email="badpin@example.com") == []


# -------- Router: /api/auth/google/login --------


@pytest.mark.asyncio
async def test_oauth_login_redirect_constructs_google_authorize_url(
    async_client, monkeypatch
):
    monkeypatch.setattr(
        GoogleOAuthClient, "is_configured", property(lambda self: True)
    )
    response = await async_client.get(
        "/api/auth/google/login",
        params={"share_token": "st", "tenant_id": "tid", "pin": "123456"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    location = response.headers["location"]
    parsed = urlparse(location)
    assert parsed.scheme == "https"
    assert parsed.netloc == "accounts.google.com"
    assert parsed.path == "/o/oauth2/v2/auth"
    qs = parse_qs(parsed.query)
    assert qs["client_id"]
    assert qs["redirect_uri"] == ["http://localhost:8000/api/auth/google/callback"]
    # parse_qs turns the wire's `+` (encoded space) back into spaces; a
    # literal `openid+email+profile` here means the request is invalid_scope.
    assert qs["scope"] == ["openid email profile"]
    assert qs["state"]
    assert qs["response_type"] == ["code"]

    # oauth_state cookie carries share context, base64-url encoded JSON.
    cookie_header = response.headers.get("set-cookie", "")
    assert "oauth_state=" in cookie_header


@pytest.mark.asyncio
async def test_oauth_login_missing_client_id_returns_503(async_client, monkeypatch):
    monkeypatch.setattr(
        GoogleOAuthClient, "is_configured", property(lambda self: False)
    )
    response = await async_client.get(
        "/api/auth/google/login", follow_redirects=False
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "oauth_not_configured"


# -------- Router: /api/auth/google/callback validation --------


@pytest.mark.asyncio
async def test_oauth_callback_validates_state(async_client, monkeypatch):
    monkeypatch.setattr(
        GoogleOAuthClient, "is_configured", property(lambda self: True)
    )

    # Missing oauth_state cookie → 400 oauth_state_missing
    response = await async_client.get(
        "/api/auth/google/callback?code=anything", follow_redirects=False
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "oauth_state_missing"

    # Mismatched state → 400 oauth_state_invalid
    import base64
    import json as _json

    payload = {
        "state": "expected-state",
        "share_token": None,
        "tenant_id": None,
        "pin": None,
    }
    raw = _json.dumps(payload, separators=(",", ":")).encode("utf-8")
    token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    async_client.cookies.set("oauth_state", token)
    response = await async_client.get(
        "/api/auth/google/callback?code=anything&state=different-state",
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "oauth_state_invalid"


@pytest.mark.asyncio
async def test_oauth_callback_invalid_grant_returns_400(async_client, monkeypatch):
    async def _raise_exchange(self, *, code):
        raise OAuthExchangeError("invalid_grant")

    monkeypatch.setattr(GoogleOAuthClient, "is_configured", property(lambda self: True))
    monkeypatch.setattr(GoogleOAuthClient, "exchange_code", _raise_exchange)

    # Build a matching state cookie so the validation gates pass.
    import base64
    import json as _json

    payload = {"state": "matching-state"}
    raw = _json.dumps(payload, separators=(",", ":")).encode("utf-8")
    token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    async_client.cookies.set("oauth_state", token)

    response = await async_client.get(
        "/api/auth/google/callback?code=bad-code&state=matching-state",
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "oauth_exchange_failed"


@pytest.mark.asyncio
async def test_oauth_callback_exchanges_code_and_returns_302(
    async_client, monkeypatch
):
    monkeypatch.setattr(
        GoogleOAuthClient, "is_configured", property(lambda self: True)
    )

    async def _fake_exchange(self, *, code):
        return {
            "sub": "sub-callback-1",
            "email": "callback@example.com",
            "name": "Callback",
        }

    monkeypatch.setattr(GoogleOAuthClient, "exchange_code", _fake_exchange)

    # Plant the matching oauth_state cookie.
    import base64
    import json as _json

    payload = {"state": "matching"}
    raw = _json.dumps(payload, separators=(",", ":")).encode("utf-8")
    token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    async_client.cookies.set("oauth_state", token)

    response = await async_client.get(
        "/api/auth/google/callback?code=any&state=matching",
        follow_redirects=False,
    )
    assert response.status_code == 302
    parsed = urlparse(response.headers["location"])
    assert parsed.path == "/oauth-callback"
    qs = parse_qs(parsed.query)
    assert qs["user_id"]
    assert qs["name"] == ["Callback"]
    assert qs["email"] == ["callback@example.com"]
    assert "tenant_id" not in qs  # no share context → tenant_id absent
    assert "member_id" not in qs

    # token + refresh_token cookies set; oauth_state cleared.
    set_cookie = response.headers.get("set-cookie", "")
    assert "token=" in set_cookie
    assert "refresh_token=" in set_cookie
    assert "oauth_state=" in set_cookie  # deleted cookie: Max-Age=0

    # The handoff cookies are short-lived so a token does not linger in
    # document.cookie after /oauth-callback consumed it.
    for cookie in response.headers.get_list("set-cookie"):
        if cookie.startswith(("token=", "refresh_token=")):
            assert "Max-Age=120" in cookie
            assert "samesite=lax" in cookie.lower()


@pytest.mark.asyncio
async def test_oauth_callback_share_context_propagates_through_join(
    async_client, db_session, monkeypatch
):
    """When state cookie carries share context, callback joins the tenant."""

    tenant = Tenant(
        id=uuid.uuid4(),
        name="Prop Club",
        invite_code=secrets.token_urlsafe(8),
        share_token=uuid.uuid4(),
    )
    db_session.add(tenant)
    await db_session.flush()

    monkeypatch.setattr(
        GoogleOAuthClient, "is_configured", property(lambda self: True)
    )

    async def _fake_exchange(self, *, code):
        return {
            "sub": "sub-share-cb",
            "email": "share-cb@example.com",
            "name": "Share CB",
        }

    monkeypatch.setattr(GoogleOAuthClient, "exchange_code", _fake_exchange)

    import base64
    import json as _json

    payload = {
        "state": "matching",
        "share_token": str(tenant.share_token),
        "tenant_id": str(tenant.id),
        "pin": None,
    }
    raw = _json.dumps(payload, separators=(",", ":")).encode("utf-8")
    token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    async_client.cookies.set("oauth_state", token)

    response = await async_client.get(
        "/api/auth/google/callback?code=any&state=matching",
        follow_redirects=False,
    )
    assert response.status_code == 302
    parsed = urlparse(response.headers["location"])
    qs = parse_qs(parsed.query)
    assert qs["tenant_id"] == [str(tenant.id)]
    assert qs["member_id"]

    # Confirm the TenantMember row exists with the new user.
    member_id = uuid.UUID(qs["member_id"][0])
    member = await db_session.get(TenantMember, member_id)
    assert member is not None
    assert member.tenant_id == tenant.id
    assert member.user_id is not None


# -------- Client config gating --------


def test_google_oauth_client_is_configured_when_id_missing():
    client = GoogleOAuthClient(client_id=None, client_secret="any")
    assert client.is_configured is False
    with pytest.raises(OAuthNotConfiguredError):
        client.authorize_url(state="x")
