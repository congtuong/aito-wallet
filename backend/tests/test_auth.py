import uuid
from tests.conftest import register_user_via_api
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from courtpay.auth.jwt import create_token, verify_token
from courtpay.auth.password import hash_password, verify_password
from courtpay.models.user import User
from courtpay.schemas.auth import RegisterRequest


class TestPasswordHelpers:
    def test_hash_password_returns_different_hash(self):
        password = "plainpassword"
        hash1 = hash_password(password)
        hash2 = hash_password(password)
        assert hash1 != hash2
        assert hash1 != password

    def test_verify_password_correct(self):
        password = "correctpassword"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True

    def test_verify_password_wrong(self):
        password = "correctpassword"
        wrong = "wrongpassword"
        hashed = hash_password(password)
        assert verify_password(wrong, hashed) is False


class TestTokenHelpers:
    def test_create_token_contains_user_id(self):
        user_id = str(uuid.uuid4())
        token = create_token(user_id)
        assert isinstance(token, str)
        assert len(token) > 0

    def test_verify_valid_token(self):
        user_id = str(uuid.uuid4())
        token = create_token(user_id)
        payload = verify_token(token)
        assert payload["sub"] == user_id
        assert "exp" in payload
        assert "iat" in payload

    def test_verify_expired_token_raises(self):
        from unittest.mock import patch

        user_id = str(uuid.uuid4())
        with patch("courtpay.shared.time.now_utc") as mock_now:
            # Create token in the past
            past = datetime.now(timezone.utc) - timedelta(days=2)
            mock_now.return_value = past

            from courtpay.config import settings
            expiration = timedelta(minutes=settings.jwt_expiration_minutes)

            payload = {
                "sub": user_id,
                "exp": past + expiration,
                "iat": past,
            }
            import jwt
            token = jwt.encode(payload, "change-me", algorithm="HS256")

        # Now verify should fail
        with pytest.raises(Exception):  # jwt.InvalidTokenError
            verify_token(token)

    def test_verify_invalid_token_raises(self):
        with pytest.raises(Exception):  # jwt.InvalidTokenError
            verify_token("invalid.token.string")


class TestAuthService:
    @pytest.mark.asyncio
    async def test_register_new_user(self, db_session, monkeypatch):
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        user, _join_result = await service.register(
            email="test@example.com",
            password="password123",  # pragma: allowlist secret
            name="Test User",
            phone="0912345678"
        )

        assert user.id is not None
        assert user.email == "test@example.com"
        assert user.name == "Test User"
        assert user.phone == "+84912345678"
        assert user.password_hash != "password123"

    @pytest.mark.asyncio
    async def test_register_duplicate_email_raises(self, db_session, monkeypatch):
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        _user, _join_result = await service.register(
            email="test@example.com",
            password="password123",  # pragma: allowlist secret
            name="Test User",
        )

        with pytest.raises(ValueError, match="already registered"):
            _user, _join_result = await service.register(
                email="test@example.com",
                password="different456",
                name="Another User",
            )

    @pytest.mark.asyncio
    async def test_login_correct_password(self, db_session, monkeypatch):
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        user, _join_result = await service.register(
            email="test@example.com",
            password="password123",  # pragma: allowlist secret
            name="Test User",
        )

        res = await service.login("test@example.com", "password123")
        assert "access_token" in res
        assert "refresh_token" in res

    @pytest.mark.asyncio
    async def test_login_wrong_password_raises(self, db_session, monkeypatch):
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        _user, _join_result = await service.register(
            email="test@example.com",
            password="password123",  # pragma: allowlist secret
            name="Test User",
        )

        with pytest.raises(ValueError, match="Invalid credentials"):
            await service.login("test@example.com", "wrongpassword")

    @pytest.mark.asyncio
    async def test_login_nonexistent_user_raises(self, db_session, monkeypatch):
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        with pytest.raises(ValueError, match="Invalid credentials"):
            await service.login("nonexistent@example.com", "password123")

    @pytest.mark.asyncio
    async def test_get_current_user_valid_token(self, db_session, monkeypatch):
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        user, _join_result = await service.register(
            email="test@example.com",
            password="password123",  # pragma: allowlist secret
            name="Test User",
        )

        res = await service.login("test@example.com", "password123")
        current_user = await service.get_current_user(res["access_token"])

        assert current_user.id == user.id
        assert current_user.email == "test@example.com"

    @pytest.mark.asyncio
    async def test_get_current_user_invalid_token_raises(self, db_session, monkeypatch):
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        with pytest.raises(ValueError, match="Invalid token"):
            await service.get_current_user("invalid.token")


class TestAuthRouter:
    @pytest.mark.asyncio
    async def test_register_endpoint(self, db_session, monkeypatch, db_override):
        from courtpay.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Two-step flow: send-code + verify-code. phone is collected
            # by send-code's downstream create flow.
            from courtpay.services.auth.verification_service import VerificationService

            async def noop_send_email(self, *, to_email, name, code):
                return True

            monkeypatch.setattr(VerificationService, "_send_email", noop_send_email)
            monkeypatch.setattr(
                VerificationService, "_generate_code", lambda self: "111111"
            )

            send = await client.post(
                "/api/auth/register/send-code",
                json={"email": "test@example.com", "name": "Test User"},
            )
            assert send.status_code == 202, send.text
            response = await client.post(
                "/api/auth/register/verify-code",
                json={
                    "email": "test@example.com",
                    "password": "password123",  # pragma: allowlist secret
                    "confirm_password": "password123",  # pragma: allowlist secret
                    "name": "Test User",
                    "code": "111111",
                },
            )
            assert response.status_code == 200
            data = response.json()
            assert "access_token" in data
            assert "refresh_token" in data
            assert data["email"] == "test@example.com"
            assert data["name"] == "Test User"

        app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_login_endpoint(self, db_session, monkeypatch, db_override):
        from courtpay.main import app
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        # First register a user
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)
        _user, _join_result = await service.register(
            email="test@example.com",
            password="password123",  # pragma: allowlist secret
            name="Test User",
        )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/auth/login",
                json={
                    "email": "test@example.com",
                    "password": "password123"
                }
            )
            assert response.status_code == 200
            data = response.json()
            assert "access_token" in data
            assert "refresh_token" in data
            assert data["email"] == "test@example.com"

        app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_login_wrong_password(self, db_session, monkeypatch, db_override):
        from courtpay.main import app
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        # First register a user
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)
        _user, _join_result = await service.register(
            email="test@example.com",
            password="password123",  # pragma: allowlist secret
            name="Test User",
        )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/auth/login",
                json={
                    "email": "test@example.com",
                    "password": "wrongpassword"
                }
            )
            assert response.status_code == 401

        app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_me_endpoint(self, db_session, monkeypatch, db_override):
        from courtpay.main import app
        from courtpay.services.auth.service import AuthService
        from courtpay.shared.repository import SQLAlchemyRepository

        # First register a user
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)
        _user, _join_result = await service.register(
            email="test@example.com",
            password="password123",  # pragma: allowlist secret
            name="Test User",
        )
        res = await service.login("test@example.com", "password123")
        token = res["access_token"]

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(
                "/api/auth/me",
                headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 200
            data = response.json()
            assert data["email"] == "test@example.com"
            assert data["name"] == "Test User"

        app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_me_no_auth(self, db_session, monkeypatch, db_override):
        from courtpay.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/auth/me")
            assert response.status_code == 401

        app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_me_bank_account_endpoint_returns_current_config(self, async_client, monkeypatch):
        body = await register_user_via_api(async_client, email="bank-user@example.com", name="Bank User", password="SecurePass123!", monkeypatch=monkeypatch)  # pragma: allowlist secret
        token = body["token"]

        update_response = await async_client.patch(
            "/api/auth/me/bank-account",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "bank_bin": "970422",
                "bank_account_number": "123456789",
                "bank_account_name": "BANK USER",
                "momo_link": "https://nhantien.momo.vn/0901234567",
            },
        )
        assert update_response.status_code == 200

        response = await async_client.get(
            "/api/auth/me/bank-account",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["bank_bin"] == "970422"
        assert data["bank_account_number"] == "123456789"
        assert data["bank_account_name"] == "BANK USER"
        assert data["momo_link"] == "https://nhantien.momo.vn/0901234567"
        assert data["is_configured"] is True

    @pytest.mark.asyncio
    async def test_update_my_bank_account_requires_complete_config(self, async_client, monkeypatch):
        body = await register_user_via_api(async_client, email="partial-bank-user@example.com", name="Partial Bank User", password="SecurePass123!", monkeypatch=monkeypatch)  # pragma: allowlist secret
        token = body["token"]

        response = await async_client.patch(
            "/api/auth/me/bank-account",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "bank_bin": "970422",
                "bank_account_number": "123456789",
            },
        )

        assert response.status_code == 400
        assert "complete" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_momo_link_is_independent_from_bank_fields(self, async_client, monkeypatch):
        body = await register_user_via_api(async_client, email="momo-user@example.com", name="MoMo User", password="SecurePass123!", monkeypatch=monkeypatch)  # pragma: allowlist secret
        token = body["token"]

        response = await async_client.patch(
            "/api/auth/me/bank-account",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "momo_link": "https://nhantien.momo.vn/0901234567",
                "preferred_bank_app": "mb",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["momo_link"] == "https://nhantien.momo.vn/0901234567"
        assert data["preferred_bank_app"] == "mb"
        # A wallet link is not a bank account: "configured" stays about banks.
        assert data["is_configured"] is False

        me = await async_client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me.status_code == 200
        assert me.json()["preferred_bank_app"] == "mb"

    @pytest.mark.asyncio
    async def test_payment_preference_endpoint_leaves_payout_fields_alone(self, async_client, monkeypatch):
        body = await register_user_via_api(async_client, email="pref-user@example.com", name="Pref User", password="SecurePass123!", monkeypatch=monkeypatch)  # pragma: allowlist secret
        token = body["token"]

        await async_client.patch(
            "/api/auth/me/bank-account",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "bank_bin": "970422",
                "bank_account_number": "123456789",
                "bank_account_name": "PREF USER",
                "momo_link": "https://nhantien.momo.vn/0901234567",
            },
        )

        response = await async_client.patch(
            "/api/auth/me/payment-preference",
            headers={"Authorization": f"Bearer {token}"},
            json={"preferred_bank_app": " Mb "},
        )
        assert response.status_code == 200
        assert response.json()["preferred_bank_app"] == "mb"

        account = await async_client.get(
            "/api/auth/me/bank-account",
            headers={"Authorization": f"Bearer {token}"},
        )
        data = account.json()
        assert data["preferred_bank_app"] == "mb"
        # A preference write must not clear the receiving account or wallet.
        assert data["bank_bin"] == "970422"
        assert data["momo_link"] == "https://nhantien.momo.vn/0901234567"

        invalid = await async_client.patch(
            "/api/auth/me/payment-preference",
            headers={"Authorization": f"Bearer {token}"},
            json={"preferred_bank_app": "MB & am=1"},
        )
        assert invalid.status_code == 422

    @pytest.mark.asyncio
    async def test_momo_link_rejects_non_momo_hosts(self, async_client, monkeypatch):
        body = await register_user_via_api(async_client, email="phish-user@example.com", name="Phish User", password="SecurePass123!", monkeypatch=monkeypatch)  # pragma: allowlist secret
        token = body["token"]

        response = await async_client.patch(
            "/api/auth/me/bank-account",
            headers={"Authorization": f"Bearer {token}"},
            json={"momo_link": "https://momo.vn.evil.example/pay"},
        )

        assert response.status_code == 422
