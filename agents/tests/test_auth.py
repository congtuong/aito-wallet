"""Tests for JWT authentication module."""
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
import jwt
from fastapi import HTTPException

from courtpay_agents.auth import get_current_user, verify_tenant_member


# Test JWT_SECRET for testing
TEST_JWT_SECRET = "test-secret-key"
TEST_USER_ID = str(uuid.uuid4())
TEST_TENANT_ID = str(uuid.uuid4())
TEST_MEMBER_ID = str(uuid.uuid4())


def _db_with_password_version(version: int = 0):
    """A session stand-in whose users lookup returns *version*."""
    db = MagicMock()
    result = MagicMock()
    result.fetchone.return_value = (version,)
    db.execute = AsyncMock(return_value=result)
    return db


@pytest.fixture
def valid_token(monkeypatch):
    """Fixture for valid JWT token."""
    monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)
    payload = {"sub": TEST_USER_ID, "exp": 9999999999}
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


@pytest.fixture
def expired_token(monkeypatch):
    """Fixture for expired JWT token."""
    monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)
    payload = {"sub": TEST_USER_ID, "exp": 0}  # Expired
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


@pytest.fixture
def mock_credentials(valid_token):
    """Fixture for mock HTTPAuthorizationCredentials."""
    from fastapi.security import HTTPAuthorizationCredentials

    credentials = MagicMock(spec=HTTPAuthorizationCredentials)
    credentials.credentials = valid_token
    return credentials


class TestGetCurrentUser:
    """Tests for get_current_user function."""

    async def test_valid_jwt_returns_user_dict(self, mock_credentials, monkeypatch):
        """Test that valid JWT returns user dict with user_id."""
        monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)

        result = await get_current_user(mock_credentials, _db_with_password_version())

        assert result is not None
        assert "user_id" in result
        assert result["user_id"] == TEST_USER_ID

    async def test_missing_credentials_raises_401(self, monkeypatch):
        """Test that missing credentials raises 401."""
        monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(None)

        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Missing token"

    async def test_invalid_jwt_raises_401(self, monkeypatch):
        """Test that invalid JWT raises 401."""
        from fastapi.security import HTTPAuthorizationCredentials

        monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)

        credentials = MagicMock(spec=HTTPAuthorizationCredentials)
        credentials.credentials = "invalid-token"

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(credentials, _db_with_password_version())

        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Invalid token"

    async def test_expired_jwt_raises_401(self, expired_token, monkeypatch):
        """Test that expired JWT raises 401."""
        from fastapi.security import HTTPAuthorizationCredentials

        monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)

        credentials = MagicMock(spec=HTTPAuthorizationCredentials)
        credentials.credentials = expired_token

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(credentials, _db_with_password_version())

        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Invalid token"

    async def test_jwt_without_sub_raises_401(self, monkeypatch):
        """Test that JWT without 'sub' claim raises 401."""
        from fastapi.security import HTTPAuthorizationCredentials

        monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)

        payload = {"exp": 9999999999}  # No 'sub' claim
        token = jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")

        credentials = MagicMock(spec=HTTPAuthorizationCredentials)
        credentials.credentials = token

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(credentials, _db_with_password_version())

        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Invalid token payload"

    async def test_member_scoped_token_raises_401(self, monkeypatch):
        """A PIN ("ghost") session must not act as the account here either."""
        from fastapi.security import HTTPAuthorizationCredentials

        monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)

        payload = {"sub": TEST_USER_ID, "ghost": True, "exp": 9999999999}
        token = jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")

        credentials = MagicMock(spec=HTTPAuthorizationCredentials)
        credentials.credentials = token

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(credentials, _db_with_password_version())

        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Member session is not an account session"


class TestVerifyTenantMember:
    """Tests for verify_tenant_member function."""

    async def test_user_in_tenant_returns_membership(self, monkeypatch, db_session):
        """Test that user in tenant returns membership info."""
        monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)

        # Create a mock user dict
        user = {"user_id": uuid.UUID(TEST_USER_ID)}

        # Create tenant_members table for testing
        from sqlalchemy import text

        await db_session.execute(
            text("""
                CREATE TABLE IF NOT EXISTS tenant_members (
                    id CHAR(32) PRIMARY KEY,
                    tenant_id CHAR(32) NOT NULL,
                    user_id CHAR(32),
                    name VARCHAR NOT NULL,
                    phone VARCHAR,
                    balance INTEGER DEFAULT 0,
                    role VARCHAR DEFAULT 'member',
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    archived_at TIMESTAMP
                )
            """)
        )

        # Insert test data directly using raw SQL
        tenant_uuid = uuid.UUID(TEST_TENANT_ID)
        member_uuid = uuid.UUID(TEST_MEMBER_ID)

        await db_session.execute(
            text("""
                INSERT INTO tenant_members (id, tenant_id, user_id, name, role, balance, joined_at)
                VALUES (:id, :tenant_id, :user_id, :name, :role, :balance, datetime('now'))
            """),
            {
                "id": str(member_uuid),
                "tenant_id": str(tenant_uuid),
                "user_id": str(uuid.UUID(TEST_USER_ID)),
                "name": "Test Member",
                "role": "member",
                "balance": 0,
            }
        )
        await db_session.commit()

        # Mock get_current_user to return our test user
        async def mock_get_current_user(credentials=None):
            return user

        monkeypatch.setattr("courtpay_agents.auth.get_current_user", mock_get_current_user)

        result = await verify_tenant_member(TEST_TENANT_ID, user, db_session)

        assert result is not None
        assert result["user_id"] == uuid.UUID(TEST_USER_ID)
        assert result["tenant_id"] == tenant_uuid
        assert result["member_id"] == member_uuid
        assert result["member_name"] == "Test Member"

    async def test_user_not_in_tenant_raises_403(self, monkeypatch, db_session):
        """Test that user not in tenant raises 403."""
        monkeypatch.setattr("courtpay_agents.auth.settings.JWT_SECRET", TEST_JWT_SECRET)

        user = {"user_id": uuid.UUID(TEST_USER_ID)}

        # Create tenant_members table for testing (ensure it's empty)
        from sqlalchemy import text

        await db_session.execute(
            text("""
                CREATE TABLE IF NOT EXISTS tenant_members (
                    id CHAR(32) PRIMARY KEY,
                    tenant_id CHAR(32) NOT NULL,
                    user_id CHAR(32),
                    name VARCHAR NOT NULL,
                    phone VARCHAR,
                    balance INTEGER DEFAULT 0,
                    role VARCHAR DEFAULT 'member',
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    archived_at TIMESTAMP
                )
            """)
        )
        # Clear any existing data from previous tests
        await db_session.execute(text("DELETE FROM tenant_members"))
        await db_session.commit()

        # Mock get_current_user to return our test user
        async def mock_get_current_user(credentials=None):
            return user

        monkeypatch.setattr("courtpay_agents.auth.get_current_user", mock_get_current_user)

        with pytest.raises(HTTPException) as exc_info:
            await verify_tenant_member(TEST_TENANT_ID, user, db_session)

        assert exc_info.value.status_code == 403
        assert exc_info.value.detail == "Not a member of this tenant"
