import asyncio
import os
import uuid

# The API answers one envelope: {"ok": true, "data": …} on success and
# {"ok": false, "error": {code, message, fields}} on failure. Tests read the
# *client-visible payload*, not the transport shape, so ``Response.json`` is
# unwrapped here once: success tests see the payload object, error tests see
# the legacy ``{"detail": <code>}`` shape they already assert on. The wire
# format itself is pinned by ``tests/test_api_envelope.py`` via ``raw_json``.
import httpx as _httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.types import UserDefinedType

_original_response_json = _httpx.Response.json


def _envelope_aware_json(self):
    payload = _original_response_json(self)
    if isinstance(payload, dict) and "ok" in payload:
        if payload.get("ok") is True:
            return payload.get("data")
        error = payload.get("error") or {}
        return {"detail": error.get("code"), **error}
    return payload


_httpx.Response.json = _envelope_aware_json  # type: ignore[method-assign]


def raw_json(response):
    """The body exactly as it went over the wire (envelope included)."""
    return _original_response_json(response)


def api_data(response):
    """The ``data`` of the envelope; asserts the response succeeded."""
    payload = raw_json(response)
    assert payload.get("ok") is True, payload
    return payload["data"]


def api_error(response):
    """The ``error`` object of the envelope; asserts the response failed."""
    payload = raw_json(response)
    assert payload.get("ok") is False, payload
    return payload["error"]


# Set required environment variables for testing BEFORE importing app modules.
# Secrets must satisfy Field(min_length=32) in app.config.Settings.
os.environ.setdefault("JWT_SECRET", "test-secret-for-testing-32-chars-min-aaaa")
os.environ.setdefault(
    "ACTION_TOKEN_SECRET", "action-testing-secret-32-chars-min-aaaa"
)
os.environ.setdefault(
    "REFRESH_JWT_SECRET", "refresh-test-secret-for-testing-32-chars-min-aaaa"
)
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("JWT_EXPIRE_MINUTES", "1440")
os.environ.setdefault("REFRESH_TOKEN_EXPIRE_MINUTES", "10080")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000,http://localhost")

# Monkey-patch the settings before app modules are imported
import courtpay.config


# Create a test settings class with the correct attribute names
class _TestSettings:
    def __init__(self):
        self.DATABASE_URL = "sqlite+aiosqlite:///:memory:"
        self.JWT_SECRET = os.environ.get(
            "JWT_SECRET", "test-secret-for-testing-32-chars-min-aaaa"
        )
        self.ACTION_TOKEN_SECRET = os.environ.get(
            "ACTION_TOKEN_SECRET", "action-testing-secret-32-chars-min-aaaa"
        )
        self.REFRESH_JWT_SECRET = os.environ.get(
            "REFRESH_JWT_SECRET", "refresh-test-secret-for-testing-32-chars-min-aaaa"
        )
        self.JWT_EXPIRE_MINUTES = int(os.environ.get("JWT_EXPIRE_MINUTES", "1440"))
        self.REFRESH_TOKEN_EXPIRE_MINUTES = int(
            os.environ.get("REFRESH_TOKEN_EXPIRE_MINUTES", "10080")
        )
        self.GHOST_JWT_EXPIRE_MINUTES = int(
            os.environ.get("GHOST_JWT_EXPIRE_MINUTES", "480")
        )
        self.JWT_ALGORITHM = os.environ.get("JWT_ALGORITHM", "HS256")
        self.CORS_ORIGINS = "http://localhost:3000"
        self.TELEGRAM_BOT_TOKEN = None
        self.FRONTEND_URL = "http://localhost:3000"
        self.REDIS_HOST = "localhost"
        self.REDIS_PORT = 6379
        self.REDIS_SOCKET_TIMEOUT_SECONDS = 1.0
        # Pool knobs are read by courtpay.database._engine_options; SQLite
        # ignores them, but the settings object must expose them.
        self.DB_POOL_SIZE = 5
        self.DB_MAX_OVERFLOW = 10
        self.DB_POOL_TIMEOUT_SECONDS = 30
        self.DB_POOL_RECYCLE_SECONDS = 1800
        self.EMAIL_ENABLED = False
        self.EMAIL_FROM = "noreply@example.com"
        self.EMAIL_LOG_CODES = False
        # No trusted proxies in the offline suite: a request that carries
        # an X-Forwarded-For header must not have it believed.
        self.TRUSTED_PROXY_CIDRS = ""
        self.SMTP_HOST = None
        self.SMTP_PORT = 587
        self.SMTP_USERNAME = None
        self.SMTP_PASSWORD = None
        self.SMTP_USE_TLS = True
        self.RESET_PASSWORD_TOKEN_EXPIRE_MINUTES = 30
        self.GOOGLE_CLIENT_ID = None
        self.GOOGLE_CLIENT_SECRET = None
        self.GOOGLE_REDIRECT_URI = "http://localhost:8000/api/auth/google/callback"

        # Add the properties that the code expects
        self.jwt_expiration_minutes = self.JWT_EXPIRE_MINUTES
        self.jwt_secret = self.JWT_SECRET
        self.jwt_algorithm = self.JWT_ALGORITHM


# Replace the settings object
courtpay.config.settings = _TestSettings()

import sqlalchemy as sa
from sqlalchemy import JSON

from courtpay.models.base import Base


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
            try:
                if len(value) == 32:
                    return uuid.UUID(hex=value)
                return uuid.UUID(value)
            except ValueError:
                return uuid.UUID(value)

        return process


# Use in-memory SQLite for faster tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

from sqlalchemy import event

engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine.sync_engine, "connect")
def _register_sqlite_functions(dbapi_connection, connection_record):
    """Register custom functions for SQLite to match PostgreSQL behavior."""

    def date_trunc(precision, dt_str):
        if not dt_str:
            return None
        from datetime import datetime

        try:
            # Handle both ISO format and space format
            # SQLite sometimes returns strings for datetimes
            if isinstance(dt_str, bytes):
                dt_str = dt_str.decode()
            dt = datetime.fromisoformat(dt_str.replace(" ", "T"))
            if precision == "month":
                return dt.replace(
                    day=1, hour=0, minute=0, second=0, microsecond=0
                ).isoformat()
            if precision == "year":
                return dt.replace(
                    month=1, day=1, hour=0, minute=0, second=0, microsecond=0
                ).isoformat()
            if precision == "day":
                return dt.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
            return dt.isoformat()
        except (ValueError, TypeError):
            return dt_str

    dbapi_connection.create_function("date_trunc", 2, date_trunc)


TestSession = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


# Import model classes for fixtures
from datetime import UTC

from httpx import AsyncClient

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    # Import all models to ensure they're registered with Base
    from sqlalchemy.dialects.postgresql import JSONB

    # Replace Uuid with our custom UUID type for SQLite
    for model in Base.__subclasses__():
        for col in model.__table__.columns:
            if isinstance(col.type, sa.Uuid):
                col.type = UUID()

    # Replace JSONB with SQLite-friendly JSON for test compatibility.
    for model in Base.__subclasses__():
        for col in model.__table__.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()

    # Ghost portal restored (Phase 1 of restore-ghost-portal plan):
    # TenantMember.user_id is nullable; rows with user_id=NULL are
    # valid ghost members. No before_insert fill — the model expresses
    # the contract directly.

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(autouse=True)
async def _reset_register_rate_limiter():
    """Reset the in-process rate limiter between tests.

    The limiter is process-local — without this reset, register/verify
    counters from one test bleed into the next and unrelated tests fail
    with 429s.
    """
    from courtpay.middleware.register_rate_limit import limiter

    limiter.reset()
    yield
    limiter.reset()


@pytest_asyncio.fixture
async def db_session():
    async with TestSession() as session:
        yield session


def make_db_override(db_session: AsyncSession):
    """The app's ``get_db`` dependency, pointed at the test session.

    One implementation for every test that needs the app to talk to the
    test database instead of a real one:

        app.dependency_overrides[get_db] = make_db_override(db_session)

    Returning the function (rather than registering it) lets a test decide
    when the override is installed and when it is removed.
    """
    from courtpay.database import get_db
    from courtpay.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    return override_get_db


@pytest.fixture
def db_override(db_session: AsyncSession):
    """Register the app's ``get_db`` override for the duration of the test."""
    from courtpay.database import get_db
    from courtpay.main import app

    override = make_db_override(db_session)
    yield override
    app.dependency_overrides.pop(get_db, None)


@pytest_asyncio.fixture
async def async_client(db_session: AsyncSession):
    """Create an async HTTP client for testing the FastAPI app."""
    from typing import Annotated

    from fastapi import Depends, HTTPException, status
    from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
    from httpx import ASGITransport, AsyncClient

    from courtpay.database import get_db
    from courtpay.main import app
    from courtpay.models.user import User
    from courtpay.shared.dependencies import get_current_user as shared_get_current_user
    from courtpay.shared.repository import SQLAlchemyRepository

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
        import uuid

        from courtpay.auth.jwt import verify_token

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


# Fixtures for BankConfig tests
@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Create a test user"""
    from datetime import datetime

    user = User(
        id=uuid.uuid4(),
        name="Test User",
        email="test@example.com",
        password_hash="hashed_password",  # pragma: allowlist secret
        phone="0901234567",
        # Mark verified so write-path tests (create_event, cast_vote)
        # clear the ``requires_verified_email`` gate.
        email_verified_at=datetime.now(UTC).replace(tzinfo=None),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def test_tenant(db_session: AsyncSession) -> Tenant:
    """Create a test tenant"""
    tenant = Tenant(
        id=uuid.uuid4(),
        name="Test Tenant",
        invite_code="test123",
        share_token=uuid.uuid4(),
    )
    db_session.add(tenant)
    await db_session.commit()
    await db_session.refresh(tenant)
    return tenant


@pytest_asyncio.fixture
async def admin_member(
    db_session: AsyncSession, test_tenant: Tenant, test_user: User
) -> TenantMember:
    """Create an admin member"""
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Admin",
        role="admin",
        phone="0901234567",
    )
    db_session.add(member)
    await db_session.commit()
    await db_session.refresh(member)
    return member


@pytest_asyncio.fixture
async def regular_member(
    db_session: AsyncSession, test_tenant: Tenant, test_user: User
) -> TenantMember:
    """Create a regular member"""
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Member",
        role="member",
        phone="0901234568",
    )
    db_session.add(member)
    await db_session.commit()
    await db_session.refresh(member)
    return member


@pytest_asyncio.fixture
def auth_headers(test_user: User) -> dict:
    """Get authentication headers with admin role"""
    from courtpay.auth.jwt import create_token

    token = create_token(str(test_user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
def member_auth_headers(test_user: User) -> dict:
    """Get authentication headers for regular member"""
    from courtpay.auth.jwt import create_token

    token = create_token(str(test_user.id))
    return {"Authorization": f"Bearer {token}"}


# Fixture alias for convenience
@pytest_asyncio.fixture
def client(async_client: AsyncClient) -> AsyncClient:
    """Alias for async_client fixture for test convenience"""
    return async_client


_VERIFY_FIXED_CODE = "482910"


async def register_user_via_api(
    async_client: AsyncClient,
    *,
    email: str,
    password: str = "SecurePass123!",  # pragma: allowlist secret
    name: str = "Test User",
    share_token: str | None = None,
    tenant_id: str | None = None,
    pin: str | None = None,
    phone: str | None = None,
    ghost_token: str | None = None,
    monkeypatch=None,
) -> dict:
    """Two-step register helper for the email-verification flow.

    Returns the parsed JSON body of the ``verify-code`` response so
    callers can read ``access_token`` / ``user_id`` directly.
    """
    from courtpay.services.auth.verification_service import VerificationService

    if monkeypatch is not None:

        async def noop_send_email(self, *, to_email, name, code):
            return True

        monkeypatch.setattr(VerificationService, "_send_email", noop_send_email)
        monkeypatch.setattr(
            VerificationService, "_generate_code", lambda self: _VERIFY_FIXED_CODE
        )

    send_body: dict = {"email": email, "name": name}
    send_response = await async_client.post(
        "/api/auth/register/send-code", json=send_body
    )
    assert send_response.status_code == 202, send_response.text
    verify_body: dict = {
        "email": email,
        "password": password,
        "confirm_password": password,
        "name": name,
        "code": _VERIFY_FIXED_CODE,
    }
    if share_token is not None:
        verify_body["share_token"] = share_token
    if tenant_id is not None:
        verify_body["tenant_id"] = tenant_id
    if ghost_token is not None:
        verify_body["ghost_token"] = ghost_token
    if pin is not None:
        verify_body["pin"] = pin
    if phone is not None:
        verify_body["phone"] = phone
    verify_response = await async_client.post(
        "/api/auth/register/verify-code", json=verify_body
    )
    assert verify_response.status_code == 200, verify_response.text
    return verify_response.json()


@pytest_asyncio.fixture
async def verified_user_headers(async_client: AsyncClient, monkeypatch):
    """Register a fully-verified user; return Authorization headers.

    Drops the verification email side-effect via a ``_send_email``
    monkeypatch and pins the code so the test can submit it via the
    verify-code step. The freshly-registered user is therefore
    ``email_verified_at IS NOT NULL`` — required by the
    ``requires_verified_email`` write-path gate.
    """
    email = f"verified-{uuid.uuid4()}@example.com"
    body = await register_user_via_api(
        async_client, email=email, monkeypatch=monkeypatch
    )
    return {"Authorization": f"Bearer {body['token']}"}


@pytest_asyncio.fixture
async def verified_admin_user_headers(
    db_session: AsyncSession, verified_user_headers: dict
):
    """Verified user + first tenant created + admin role + auth headers.

    Used by write-path tests that need the user to be both
    ``email_verified`` and a tenant admin (e.g. create_event,
    update_tenant). The first tenant is created via the service so the
    owner's TenantMember carries the owner role.
    """
    from courtpay.auth.jwt import verify_token
    from courtpay.services.tenants.service import TenantService

    token_str = verified_user_headers["Authorization"].split(" ", 1)[1]
    payload = verify_token(token_str)
    user_id = uuid.UUID(payload["sub"])

    svc = TenantService(db_session)
    await svc.create(user_id, "Verified Club")
    return verified_user_headers


async def create_closed_invoice(
    db_session: AsyncSession,
    *,
    tenant_id,
    paid_by_id,
    debtor_id,
    total_amount: int,
):
    """Create a closed cash-out and return the debt it produced.

    Cash can only be recorded against debt an invoice created, so tests that
    need a payable debt build one the way the app does: one member fronts the
    bill, the other is a participant, and closing the invoice creates a pending
    transfer from the debtor to the member who paid (``total_amount / 2``).
    """
    from sqlalchemy import select

    from courtpay.models.transfer import Transfer
    from courtpay.services.cash_outs.service import CashOutService

    service = CashOutService(db_session)
    cash_out = await service.create(
        tenant_id=tenant_id,
        created_by=paid_by_id,
        paid_by=paid_by_id,
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": total_amount,
                "participant_ids": [paid_by_id, debtor_id],
            }
        ],
    )
    for _ in range(6):
        current = await service.get_with_participants(cash_out.id)
        if current.status != "pending_approval":
            break
        voted = {approval.member_id for approval in current.approvals}
        next_voter = next(
            (voter for voter in current.voter_ids if voter not in voted), None
        )
        if next_voter is None:
            break
        await service.cast_vote(cash_out.id, next_voter, "approve")

    statement = select(Transfer).where(
        Transfer.cash_out_id == cash_out.id,
        Transfer.from_member_id == debtor_id,
        Transfer.to_member_id == paid_by_id,
    )
    return cash_out, (await db_session.execute(statement)).scalar_one()
