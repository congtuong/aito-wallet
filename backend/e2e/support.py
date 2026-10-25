"""Shared helpers for the live-stack e2e suite.

Every endpoint / path is read from the environment so a run can be pointed
at a different stack:

- ``E2E_BASE_URL``      API base URL (default ``http://localhost:8000``)
- ``E2E_DATABASE_URL``  Postgres DSN used for seeding and assertions
- ``E2E_COMPOSE_FILES`` colon-separated compose files used to read the
  email verification codes out of the container logs
- ``E2E_COMPOSE_CWD``   working directory for the ``docker compose`` call
- ``E2E_CODE_LOG_TIMEOUT`` seconds to wait for a verification code (30)
"""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, TypeVar

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import delete, select, update  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool  # noqa: E402

from courtpay.auth.password import hash_password  # noqa: E402
from courtpay.utils.phone import to_e164  # noqa: E402
from courtpay.models.activity_log import ActivityLog  # noqa: E402
from courtpay.models.notification import Notification  # noqa: E402
from courtpay.models.tenant import Tenant  # noqa: E402
from courtpay.models.tenant_member import TenantMember  # noqa: E402
from courtpay.models.user import User  # noqa: E402

BASE_URL = os.environ.get("E2E_BASE_URL", "http://localhost:8000")
DATABASE_URL = os.environ.get(
    "E2E_DATABASE_URL",
    "postgresql+asyncpg://app:password@localhost:5436/badminton",  # pragma: allowlist secret
)
COMPOSE_FILES = [
    name
    for name in os.environ.get(
        "E2E_COMPOSE_FILES", "docker-compose.dev.yml:docker-compose.e2e.yml"
    ).split(":")
    if name
]
COMPOSE_CWD = os.environ.get("E2E_COMPOSE_CWD", str(REPO_ROOT))
CODE_LOG_TIMEOUT = float(os.environ.get("E2E_CODE_LOG_TIMEOUT", "30"))

T = TypeVar("T")


class LiveDatabase:
    """Direct Postgres access for seeding rows and asserting on them.

    Each operation runs in its own short-lived event loop with a
    null-pooled engine, so no connection is ever reused across loops.
    """

    def __init__(self, url: str = DATABASE_URL) -> None:
        self._url = url

    def run(self, operation: Callable[[Any], Awaitable[T]]) -> T:
        """Run *operation* (an async callable receiving a session)."""

        async def _main() -> T:
            engine = create_async_engine(self._url, poolclass=NullPool)
            try:
                async with async_sessionmaker(
                    engine, expire_on_commit=False
                )() as session:
                    result = await operation(session)
                    await session.commit()
                    return result
            finally:
                await engine.dispose()

        return asyncio.run(_main())


@dataclass(frozen=True)
class SeededTenant:
    """A tenant plus its owner/admin account."""

    tenant_id: str
    name: str
    share_token: str
    admin_user_id: str
    admin_email: str
    admin_password: str
    admin_member_id: str


@dataclass(frozen=True)
class SeededGhost:
    """A ghost (PIN-only) tenant member."""

    member_id: str
    name: str
    pin: str | None
    phone: str


class Seeder:
    """Creates the rows a journey needs and removes them afterwards."""

    def __init__(self, database: LiveDatabase) -> None:
        self._database = database
        self._tenant_ids: list[str] = []
        self._user_ids: list[str] = []

    def create_tenant(self, *, label: str = "e2e") -> SeededTenant:
        """Create a tenant with an owner account and an owner member row."""
        tenant_id = uuid.uuid4()
        share_token = str(uuid.uuid4())
        admin_user_id = uuid.uuid4()
        admin_email = f"e2e-admin-{uuid.uuid4().hex[:12]}@example.com"
        admin_password = "e2e-admin-password"  # pragma: allowlist secret
        name = f"e2e-{label}-{tenant_id.hex[:8]}"

        async def _create(session: Any) -> str:
            session.add(
                Tenant(
                    id=tenant_id,
                    name=name,
                    invite_code=uuid.uuid4().hex[:11],
                    share_token=share_token,
                )
            )
            session.add(
                User(
                    id=admin_user_id,
                    email=admin_email,
                    password_hash=hash_password(admin_password),
                    name="E2E Admin",
                    email_verified_at=datetime.now(timezone.utc),
                )
            )
            await session.flush()
            admin_member = TenantMember(
                tenant_id=tenant_id,
                user_id=admin_user_id,
                name="E2E Admin",
                role="owner",
                auth_version=0,
            )
            session.add(admin_member)
            await session.flush()
            return str(admin_member.id)

        admin_member_id = self._database.run(_create)
        self._tenant_ids.append(str(tenant_id))
        self._user_ids.append(str(admin_user_id))
        return SeededTenant(
            tenant_id=str(tenant_id),
            name=name,
            share_token=share_token,
            admin_user_id=str(admin_user_id),
            admin_email=admin_email,
            admin_password=admin_password,
            admin_member_id=admin_member_id,
        )

    def add_ghost(
        self,
        tenant_id: str,
        *,
        name: str = "Ghost",
        pin: str | None = "123456",
        phone: str | None = None,
        archived: bool = False,
    ) -> SeededGhost:
        """Create a PIN-only member (``user_id IS NULL``) in *tenant_id*."""
        member_id = uuid.uuid4()
        if phone is None:
            # A real, unique phone in the default region (VN) — the
            # identifier the member types at the group's shared link.
            # The prefix is fixed to an allocated range: a number outside
            # one does not parse, and an unparseable phone is stored as
            # NULL — the member would then have no phone to sign in with.
            phone = f"0912{uuid.uuid4().int % 1_000_000:06d}"
            while to_e164(phone) is None:
                phone = f"0912{uuid.uuid4().int % 1_000_000:06d}"

        async def _create(session: Any) -> str:
            session.add(
                TenantMember(
                    id=member_id,
                    tenant_id=uuid.UUID(tenant_id),
                    user_id=None,
                    name=name,
                    phone=phone,
                    role="member",
                    pin_hash=hash_password(pin) if pin else None,
                    pin_disabled_at=None,
                    auth_version=0,
                    archived_at=(
                        datetime.now(timezone.utc).replace(tzinfo=None)
                        if archived
                        else None
                    ),
                )
            )
            await session.flush()
            return str(member_id)

        created = self._database.run(_create)
        return SeededGhost(member_id=created, name=name, pin=pin, phone=phone)

    def cleanup(self) -> None:
        """Delete every row this seeder created, leaving other rows alone."""
        tenant_ids = [uuid.UUID(value) for value in self._tenant_ids]
        user_ids = [uuid.UUID(value) for value in self._user_ids]
        if not tenant_ids and not user_ids:
            return

        async def _cleanup(session: Any) -> None:
            if tenant_ids:
                member_ids = (
                    (
                        await session.execute(
                            select(TenantMember.id).where(
                                TenantMember.tenant_id.in_(tenant_ids)
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                linked_user_ids = (
                    (
                        await session.execute(
                            select(TenantMember.user_id).where(
                                TenantMember.tenant_id.in_(tenant_ids),
                                TenantMember.user_id.is_not(None),
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                await session.execute(
                    delete(ActivityLog).where(ActivityLog.tenant_id.in_(tenant_ids))
                )
                if member_ids:
                    await session.execute(
                        delete(Notification).where(
                            Notification.member_id.in_(member_ids)
                        )
                    )
                await session.execute(
                    delete(TenantMember).where(TenantMember.tenant_id.in_(tenant_ids))
                )
                await session.execute(delete(Tenant).where(Tenant.id.in_(tenant_ids)))
                user_ids.extend(value for value in linked_user_ids if value)
            if user_ids:
                await session.execute(delete(User).where(User.id.in_(user_ids)))

        self._database.run(_cleanup)
        self._tenant_ids.clear()
        self._user_ids.clear()


async def _load_member_row(session: Any, member_id: str) -> dict[str, Any] | None:
    row = (
        (
            await session.execute(
                select(TenantMember).where(TenantMember.id == uuid.UUID(member_id))
            )
        )
        .scalars()
        .first()
    )
    if row is None:
        return None
    return {
        "member_id": str(row.id),
        "tenant_id": str(row.tenant_id),
        "user_id": str(row.user_id) if row.user_id else None,
        "name": row.name,
        "phone": row.phone,
        "role": row.role,
        "pin_hash": row.pin_hash,
        "auth_version": row.auth_version,
        "archived_at": row.archived_at,
        "pin_disabled_at": row.pin_disabled_at,
    }


def member_row(database: LiveDatabase, member_id: str) -> dict[str, Any] | None:
    """Return the ``tenant_members`` row for *member_id* as a plain dict."""
    return database.run(lambda session: _load_member_row(session, member_id))


async def _load_ghost_login_outcomes(session: Any, member_id: str) -> list[str]:
    rows = (
        (
            await session.execute(
                select(ActivityLog).where(
                    ActivityLog.entity_id == uuid.UUID(member_id),
                    ActivityLog.action == "ghost_login",
                )
            )
        )
        .scalars()
        .all()
    )
    return [row.changes.get("outcome") for row in rows if row.changes]


def ghost_login_outcomes(database: LiveDatabase, member_id: str) -> list[str]:
    """The recorded outcomes of the PIN-login attempts for *member_id*.

    A failed attempt has to leave a trace: the request ends with an
    error, and the audit row would be rolled back with it.
    """
    return database.run(lambda session: _load_ghost_login_outcomes(session, member_id))


def lock_member(database: LiveDatabase, member_id: str) -> None:
    """Disable the member's PIN — the state the lockout path writes."""

    async def _lock(session: Any) -> None:
        await session.execute(
            update(TenantMember)
            .where(TenantMember.id == uuid.UUID(member_id))
            .values(pin_disabled_at=datetime.now())
        )

    database.run(_lock)


async def _count_members(session: Any, tenant_id: str, user_id: str) -> int:
    result = await session.execute(
        select(TenantMember).where(
            TenantMember.tenant_id == uuid.UUID(tenant_id),
            TenantMember.user_id == uuid.UUID(user_id),
        )
    )
    return len(result.scalars().all())


def count_members_for_user(database: LiveDatabase, tenant_id: str, user_id: str) -> int:
    """Count the tenant members linked to *user_id* in *tenant_id*."""
    return database.run(lambda session: _count_members(session, tenant_id, user_id))


def compose_logs() -> str:
    """Return the recent ``backend`` + ``worker`` container logs."""
    command = ["docker", "compose"]
    for name in COMPOSE_FILES:
        command += ["-f", name]
    command += ["logs", "--no-color", "--since", "10m", "backend", "worker"]
    result = subprocess.run(
        command,
        cwd=COMPOSE_CWD,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise AssertionError(f"`{' '.join(command)}` failed: {result.stderr.strip()}")
    return result.stdout


def read_verification_code(email: str, *, timeout: float | None = None) -> str:
    """Poll the container logs for the 6-digit code sent to *email*.

    The dev stack prints ``email-verification-code email=<email> code=123456``
    from the worker that dispatches the mail.
    """
    wait_for = CODE_LOG_TIMEOUT if timeout is None else timeout
    pattern = re.compile(
        r"email-verification-code\s+email=" + re.escape(email) + r"\s+code=(\d{6})"
    )
    deadline = time.monotonic() + wait_for
    while True:
        match = pattern.search(compose_logs())
        if match:
            return match.group(1)
        if time.monotonic() >= deadline:
            raise AssertionError(
                f"No verification code for {email} appeared in the compose "
                f"logs within {wait_for}s"
            )
        time.sleep(1.0)
