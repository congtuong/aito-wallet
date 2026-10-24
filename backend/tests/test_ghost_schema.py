"""Schema-level coverage for the re-introduced ghost-member pathway.

Migration 037 reverses the 035 deprecation: ``tenant_members.user_id``
becomes nullable, and the per-member ``pin_hash``, ``pin_disabled_at``,
and ``auth_version`` columns return.

These tests pin the schema contract — anything that produces or queries
a ghost relies on them being present and well-typed.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.shared.repository import SQLAlchemyRepository


# Pin hash produced by bcrypt with cost 12. Fixed string is fine here —
# we only verify the column round-trips a bcrypt-shaped value.
PIN_HASH = "$2b$12$" + "x" * 53  # placeholder; validates the column shape


async def _make_tenant(db_session: AsyncSession) -> Tenant:
    repo = SQLAlchemyRepository(Tenant, db_session)
    return await repo.create(
        name="Ghost Schema Club", invite_code=uuid.uuid4().hex[:11]
    )


@pytest.mark.asyncio
async def test_ghost_row_with_null_user_id_persists(db_session: AsyncSession):
    """A row with ``user_id=None`` is accepted at the DB level.

    Pre-Phase 1: column is NOT NULL; raw INSERT with NULL raised
    IntegrityError. Post-Phase 1: same INSERT succeeds and the row
    round-trips with ``user_id IS NULL``.
    """
    tenant = await _make_tenant(db_session)

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Phantom",
        balance=0,
        role="guest",
        pin_hash=PIN_HASH,
        auth_version=0,
    )
    db_session.add(member)
    await db_session.flush()
    await db_session.commit()

    repo = SQLAlchemyRepository(TenantMember, db_session)
    loaded = await repo.get_by_id(member.id)
    assert loaded is not None
    assert loaded.user_id is None
    assert loaded.pin_hash == PIN_HASH
    assert loaded.role == "guest"


@pytest.mark.asyncio
async def test_pin_disabled_at_round_trips(db_session: AsyncSession):
    """``pin_disabled_at`` stores a tz-naive UTC datetime."""
    tenant = await _make_tenant(db_session)
    locked_at = datetime.now(timezone.utc).replace(tzinfo=None)

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Locked",
        role="guest",
        pin_hash=PIN_HASH,
        pin_disabled_at=locked_at,
        auth_version=0,
    )
    db_session.add(member)
    await db_session.flush()
    await db_session.commit()

    repo = SQLAlchemyRepository(TenantMember, db_session)
    loaded = await repo.get_by_id(member.id)
    assert loaded is not None
    assert loaded.pin_disabled_at is not None
    # Equality on the wall-clock; SQLite strips tzinfo on storage.
    assert loaded.pin_disabled_at == locked_at


@pytest.mark.asyncio
async def test_auth_version_defaults_to_zero(db_session: AsyncSession):
    """``auth_version`` defaults to 0 when not supplied."""
    tenant = await _make_tenant(db_session)

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name="Default",
        role="guest",
        pin_hash=PIN_HASH,
        # auth_version omitted on purpose — relies on server_default 0
    )
    db_session.add(member)
    await db_session.flush()
    await db_session.commit()

    repo = SQLAlchemyRepository(TenantMember, db_session)
    loaded = await repo.get_by_id(member.id)
    assert loaded is not None
    assert loaded.auth_version == 0


@pytest.mark.asyncio
async def test_real_user_member_still_persists(db_session: AsyncSession):
    """Companion positive: real-user rows (user_id set) are still fine."""
    from courtpay.models.user import User

    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email=f"real-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",  # pragma: allowlist secret
        name="Real",
    )
    tenant = await _make_tenant(db_session)

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user.id,
        name="Linked",
        role="member",
    )
    db_session.add(member)
    await db_session.flush()
    await db_session.commit()

    repo = SQLAlchemyRepository(TenantMember, db_session)
    loaded = await repo.get_by_id(member.id)
    assert loaded is not None
    assert loaded.user_id == user.id
    assert loaded.pin_hash is None
    assert loaded.auth_version == 0
