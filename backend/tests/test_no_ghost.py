"""Regression: ghost-member pathway is dead.

The deprecation contract: every ``TenantMember`` row is linked to a real
``User`` (``user_id IS NOT NULL``). Pre-account "ghost" rows are no
longer produced by any flow; the schema must refuse to persist one.

This test asserts the schema-level guarantee directly via raw SQL so it
bypasses any test-side ergonomic shims (the conftest installs a
``before_insert`` listener that auto-fills ``user_id`` for fixtures
that don't care about the user account). The migration contract is the
DB-level NOT NULL, not the application-level guard.
"""
from __future__ import annotations

import uuid
from datetime import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.shared.repository import SQLAlchemyRepository


async def _create_tenant(db_session: AsyncSession) -> Tenant:
    user_repo = SQLAlchemyRepository(User, db_session)
    owner = await user_repo.create(
        id=uuid.uuid4(),
        email=f"owner-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",
        name="Owner",
    )
    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    return await tenant_repo.create(name="No Ghost Club", invite_code=uuid.uuid4().hex[:11])


@pytest.mark.asyncio
async def test_tenant_member_user_id_is_not_null(db_session: AsyncSession):
    """Raw SQL insert with user_id=NULL must be refused at the DB level.

    Pre-deprecation the column was nullable and ghosts were first-class.
    Post-deprecation the schema (model + migration 035) enforces NOT NULL
    so a regression of the ghost pathway surfaces as a DB-level error
    instead of a silently-broken membership row.
    """
    tenant = await _create_tenant(db_session)

    member_id = uuid.uuid4()
    with pytest.raises(IntegrityError):
        await db_session.execute(
            text(
                "INSERT INTO tenant_members "
                "(id, tenant_id, user_id, name, balance, role, joined_at) "
                "VALUES (:id, :tid, NULL, 'Phantom', 0, 'member', :ts)"
            ),
            {
                "id": str(member_id),
                "tid": str(tenant.id),
                "ts": datetime.now(),
            },
        )
    await db_session.rollback()


@pytest.mark.asyncio
async def test_tenant_member_with_user_id_persists(db_session: AsyncSession):
    """The happy path: a real user_id writes successfully.

    Companion to the negative test above — proves the constraint does
    not over-reach. Without this, a too-strict schema (e.g. requiring
    a non-null phone) would silently break new-member onboarding.
    """
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.create(
        id=uuid.uuid4(),
        email=f"real-{uuid.uuid4().hex[:8]}@example.com",  # pragma: allowlist secret
        password_hash="hash",
        name="Real",
    )
    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    tenant = await tenant_repo.create(name="Real Club", invite_code=uuid.uuid4().hex[:11])

    member = TenantMember(
        tenant_id=tenant.id,
        user_id=user.id,
        name="Real Member",
        phone=None,
        balance=0,
        role="member",
    )
    db_session.add(member)
    await db_session.flush()

    assert member.user_id == user.id
    assert member.id is not None
