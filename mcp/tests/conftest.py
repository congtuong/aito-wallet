# Set required environment variables for testing BEFORE any imports
import os

# IMPORTANT: Set these before any imports to prevent database connection errors
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ.setdefault("MCP_PORT", "8002")
# Required by Settings (Field(min_length=32)); tests use their own values.
os.environ.setdefault("JWT_SECRET", "mcp-test-jwt-secret-32-chars-minimum-aaaa")
os.environ.setdefault("MCP_API_KEY", "mcp-test-api-key-32-chars-minimum-bbbbbb")

import asyncio
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import Text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.types import UserDefinedType

from courtpay_mcp.models.base import Base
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
    from courtpay_mcp.models import (
        tenant, tenant_member, cash_out, transfer, user,
        bank_config, notification, activity_log, cash_out_note,
        recurring_cash_out, settlement, event,
    )

    # Replace Uuid with our custom UUID type for SQLite
    for model in Base.__subclasses__():
        for col in model.__table__.columns:
            if isinstance(col.type, sa.Uuid):
                col.type = UUID()

    # Replace JSONB with Text for SQLite compatibility
    for model in Base.__subclasses__():
        for col in model.__table__.columns:
            if hasattr(col.type, "__class__") and "JSONB" in str(col.type.__class__):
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


def make_db_override(db_session: AsyncSession):
    """A ``get_db`` stand-in that yields the test session.

    One implementation for every test that patches the MCP server's
    database dependency:

        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
    """
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def override_get_db():
        yield db_session

    return override_get_db


def make_uuid() -> str:
    return str(uuid.uuid4())
