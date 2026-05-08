import uuid
import pytest
from app.auth.jwt import verify_token
from app.models.user import User
from app.services.auth.service import AuthService
from app.shared.repository import SQLAlchemyRepository

@pytest.mark.asyncio
class TestAuthRefresh:
    async def test_login_returns_both_tokens(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        await service.register(
            email="refresh@example.com", # pragma: allowlist secret
            password="password123", # pragma: allowlist secret
            name="Refresh User"
        )

        response = await service.login("refresh@example.com", "password123") # pragma: allowlist secret
        assert "access_token" in response
        assert "refresh_token" in response

        # Verify types
        access_payload = verify_token(response["access_token"], expected_type="access")
        refresh_payload = verify_token(response["refresh_token"], expected_type="refresh")

        assert access_payload["sub"] == refresh_payload["sub"]

    async def test_refresh_token_rotation(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        await service.register(
            email="rotate@example.com", # pragma: allowlist secret
            password="password123", # pragma: allowlist secret
            name="Rotate User"
        )

        login_res = await service.login("rotate@example.com", "password123") # pragma: allowlist secret
        old_refresh = login_res["refresh_token"]

        # Refresh
        refresh_res = await service.refresh(old_refresh)

        assert "access_token" in refresh_res
        assert "refresh_token" in refresh_res
        assert refresh_res["refresh_token"] != old_refresh

        # Verify new tokens
        verify_token(refresh_res["access_token"], expected_type="access")
        verify_token(refresh_res["refresh_token"], expected_type="refresh")

    async def test_refresh_with_invalid_token_raises(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        with pytest.raises(ValueError, match="Invalid refresh token"):
            await service.refresh("invalid.token.here")

    async def test_refresh_with_access_token_raises(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session)

        await service.register(
            email="wrongtype@example.com", # pragma: allowlist secret
            password="password123", # pragma: allowlist secret
            name="Wrong Type User"
        )

        tokens = await service.login("wrongtype@example.com", "password123") # pragma: allowlist secret
        access_token = tokens["access_token"]

        with pytest.raises(ValueError, match="Invalid refresh token"):
            await service.refresh(access_token)
