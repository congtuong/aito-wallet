"""Pytest configuration and fixtures."""
import asyncio
import os
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy import Text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import UserDefinedType

# Set required environment variables for testing BEFORE importing app modules
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("LLM_PROVIDER", "gemini")
os.environ.setdefault("LLM_MODEL", "gemini-2.0-flash")
os.environ.setdefault("SYSTEM_ENCRYPTION_KEY", "HYlWhRNGPcc8f4YOSvXa-pID4C5S7Q3C4AbODbsbAG8=")
os.environ.setdefault("MCP_URL", "http://localhost:8002/mcp")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")
# Required by Settings (Field(min_length=32)); tests use their own values so
# they never depend on a deployment secret.
os.environ.setdefault("JWT_SECRET", "agents-test-jwt-secret-32-chars-minimum-a")
os.environ.setdefault("MCP_API_KEY", "agents-test-mcp-key-32-chars-minimum-bbb")

# Import after setting environment variables
from courtpay_agents.models.base import Base
import sqlalchemy as sa
from courtpay_agents import database as app_database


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
    poolclass=StaticPool,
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

    # Replace Uuid with our custom UUID type for SQLite
    for model in Base.__subclasses__():
        for col in model.__table__.columns:
            if isinstance(col.type, sa.Uuid):
                col.type = UUID()

    # Replace JSONB with Text for SQLite compatibility
    for model in Base.__subclasses__():
        for col in model.__table__.columns:
            if hasattr(col.type, "__class__") and "JSON" in col.type.__class__.__name__:
                col.type = Text()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Make app.database use this test engine so routers / stores that
    # resolve `async_session_maker` directly share the same schema + rows.
    app_database.engine = engine
    app_database.async_session_maker = TestSession

    yield

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db_session():
    async with TestSession() as session:
        yield session


def make_db_override(db_session: AsyncSession):
    """The app's ``get_db`` dependency, pointed at the test session.

    One implementation for every test that needs the app to talk to the
    test database instead of a real one:

        app.dependency_overrides[get_db] = make_db_override(db_session)
    """
    from courtpay_agents.database import get_db
    from courtpay_agents.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    return override_get_db


@pytest.fixture
def tenant_id() -> uuid.UUID:
    """Fixture for tenant ID."""
    return uuid.uuid4()


@pytest.fixture
def member_id() -> uuid.UUID:
    """Fixture for member ID."""
    return uuid.uuid4()


@pytest.fixture
def user_id() -> uuid.UUID:
    """Fixture for user ID."""
    return uuid.uuid4()


@pytest.fixture
def mock_db_session() -> AsyncMock:
    """Mock database session."""
    return AsyncMock(spec=AsyncSession)


@pytest.fixture
def mock_agent():
    """Mock Agno Agent."""
    agent = MagicMock()
    agent.run = AsyncMock(return_value="Test response")
    return agent


@pytest.fixture
def mock_mcp_tools():
    """Mock MCP tools."""
    tools = MagicMock()
    return tools


def make_uuid() -> str:
    return str(uuid.uuid4())
