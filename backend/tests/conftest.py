import asyncio
import os
import sys
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import Text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.types import UserDefinedType

# Set required environment variables for testing BEFORE importing app modules
os.environ.setdefault("JWT_SECRET", "test-secret-for-testing")
os.environ.setdefault("REFRESH_JWT_SECRET", "refresh-test-secret-for-testing")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("JWT_EXPIRE_MINUTES", "1440")
os.environ.setdefault("REFRESH_TOKEN_EXPIRE_MINUTES", "10080")

# Monkey-patch the settings before app modules are imported
import app.config

# Create a test settings class with the correct attribute names
class _TestSettings:
    def __init__(self):
        self.DATABASE_URL = "sqlite+aiosqlite:///:memory:"
        self.JWT_SECRET = os.environ.get("JWT_SECRET", "test-secret-for-testing")
        self.REFRESH_JWT_SECRET = os.environ.get("REFRESH_JWT_SECRET", "refresh-test-secret-for-testing")
        self.JWT_EXPIRE_MINUTES = int(os.environ.get("JWT_EXPIRE_MINUTES", "1440"))
        self.REFRESH_TOKEN_EXPIRE_MINUTES = int(os.environ.get("REFRESH_TOKEN_EXPIRE_MINUTES", "10080"))
        self.JWT_ALGORITHM = os.environ.get("JWT_ALGORITHM", "HS256")
        self.CORS_ORIGINS = "http://localhost:3000"

        # Add the properties that the code expects
        self.jwt_expiration_minutes = self.JWT_EXPIRE_MINUTES
        self.jwt_secret = self.JWT_SECRET
        self.jwt_algorithm = self.JWT_ALGORITHM

# Replace the settings object
app.config.settings = _TestSettings()

from app.models.base import Base
import sqlalchemy as sa


# Custom UUID type for SQLite compatibility
class UUID(UserDefinedType):
    cache_ok = True

    def get_col_spec(self):
        return "CHAR(32)"

    def bind_processor(self, dialect):
        def process(value):
            if value is None:
                return None
            return value.hex if hasattr(value, "hex") else str(value)
        return process

    def result_processor(self, dialect, coltype):
        def process(value):
            if value is None:
                return None
            return uuid.UUID(hex=value)
        return process


# Use in-memory SQLite for faster tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)
TestSession = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    # Import all models to ensure they're registered with Base
    from app.models import (
        activity_log,
        bank_transfer_request,
        cash_out,
        cash_out_note,
        notification,
        payment,
        tenant,
        tenant_member,
        transfer,
        user,
        recurring_cash_out,
        cash_out_note,
    )
    from sqlalchemy.dialects.postgresql import JSONB

    # Replace Uuid with our custom UUID type for SQLite
    for model in Base.__subclasses__():
        for col in model.__table__.columns:
            if isinstance(col.type, sa.Uuid):
                col.type = UUID()

    # Replace JSONB with Text for SQLite compatibility
    for model in Base.__subclasses__():
        for col in model.__table__.columns:
            if isinstance(col.type, JSONB):
                col.type = Text()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db_session():
    async with TestSession() as session:
        yield session


@pytest_asyncio.fixture
async def async_client(db_session: AsyncSession):
    """Create an async HTTP client for testing the FastAPI app."""
    from httpx import AsyncClient, ASGITransport
    from app.main import app
    from app.database import get_db
    from app.shared.dependencies import get_current_user as shared_get_current_user
    from app.models.user import User
    from app.shared.repository import SQLAlchemyRepository
    from typing import Annotated
    from fastapi import Depends, HTTPException, status
    from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

    # Override the database dependency to use test session
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    # Create a proper dependency for get_current_user that supports Bearer tokens
    security = HTTPBearer()

    async def override_get_current_user(
        credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    ) -> User:
        """Extract and validate user from JWT token using Bearer scheme."""
        from app.auth.jwt import verify_token
        import uuid

        try:
            payload = verify_token(credentials.credentials)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
            )

        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
            )

        repo = SQLAlchemyRepository(User, db_session)
        user = await repo.get_by_id(uuid.UUID(user_id))
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )
        return user

    app.dependency_overrides[shared_get_current_user] = override_get_current_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    # Clean up overrides
    app.dependency_overrides.clear()


def make_uuid() -> str:
    return str(uuid.uuid4())
