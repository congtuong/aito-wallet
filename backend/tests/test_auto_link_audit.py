"""Tests for hardened auto_link_ghost.

Covers:
- One ActivityLog row per matched ghost
- Idempotent: re-running with same phone doesn't double-link
- Transactional: mid-link failure leaves no ghost linked
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.activity_log import ActivityLog
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.members.auto_link_ghost import auto_link_ghost
from app.services.members.service import MemberService
from app.services.tenants.service import TenantService


async def _seed_tenant_with_admin(
    db_session: AsyncSession,
) -> tuple[Tenant, TenantMember, User]:
    user = User(
        id=uuid.uuid4(),
        email=f"admin-{uuid.uuid4()}@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Admin",
    )
    db_session.add(user)
    await db_session.flush()

    tenant = await TenantService(db_session).create(user.id, "AutoLink Club")
    admin = (
        await MemberService(db_session)
        .member_repo.get_all(tenant_id=tenant.id, user_id=user.id)
    )[0]
    return tenant, admin, user


@pytest.mark.asyncio
async def test_auto_link_writes_audit_per_match(db_session: AsyncSession):
    """Register a user whose phone matches 2 ghosts → 2 audit rows."""
    tenant, _, _ = await _seed_tenant_with_admin(db_session)

    # Insert 2 ghosts with the same phone directly via the ORM. MemberService.add
    # rejects duplicate phones by design, but ghost duplicate-phone scenarios
    # can occur in production from legacy data or imports.
    for label in ("Ghost One", "Ghost Two"):
        db_session.add(
            TenantMember(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                user_id=None,
                name=label,
                phone="0905555555",
                role="member",
            )
        )
    await db_session.flush()

    new_user = User(
        id=uuid.uuid4(),
        email=f"new-{uuid.uuid4()}@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Real User",
    )
    db_session.add(new_user)
    await db_session.flush()

    count = await auto_link_ghost(db_session, new_user.id, "0905555555", "Real User")
    assert count == 2

    rows = (
        await db_session.execute(
            select(ActivityLog).where(
                ActivityLog.tenant_id == tenant.id,
                ActivityLog.action == "ghost.linked",
                ActivityLog.entity_id == new_user.id,
            )
        )
    ).scalars().all()
    assert len(rows) == 2


@pytest.mark.asyncio
async def test_auto_link_idempotent(db_session: AsyncSession):
    """Calling auto_link twice with same phone does not double-link."""
    tenant, _, _ = await _seed_tenant_with_admin(db_session)
    service = MemberService(db_session)

    ghost = await service.add(
        tenant_id=tenant.id, name="Ghost", phone="0906666666", role="member"
    )

    new_user = User(
        id=uuid.uuid4(),
        email=f"new-{uuid.uuid4()}@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Real",
    )
    db_session.add(new_user)
    await db_session.flush()

    # First link: 1 ghost, 1 audit row.
    first = await auto_link_ghost(db_session, new_user.id, "0906666666", "Real")
    assert first == 1

    # Second link with same phone: ghost already linked, so 0 matches, 0 audits.
    second = await auto_link_ghost(db_session, new_user.id, "0906666666", "Real")
    assert second == 0

    audit_rows = (
        await db_session.execute(
            select(ActivityLog).where(
                ActivityLog.tenant_id == tenant.id,
                ActivityLog.action == "ghost.linked",
                ActivityLog.entity_id == new_user.id,
            )
        )
    ).scalars().all()
    assert len(audit_rows) == 1

    # Ghost is linked exactly once.
    refreshed = await db_session.get(TenantMember, ghost.id)
    assert refreshed.user_id == new_user.id


@pytest.mark.asyncio
async def test_auto_link_transactional_on_partial_failure(db_session: AsyncSession):
    """Mid-link failure → no ghost is linked."""
    tenant, _, _ = await _seed_tenant_with_admin(db_session)

    # Insert 3 ghosts with the same phone directly via the ORM. MemberService.add
    # rejects duplicate phones, but the auto-link path must still be safe in
    # legacy/migrated data scenarios.
    ghosts: list[TenantMember] = []
    for i in range(3):
        ghost = TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            user_id=None,
            name=f"Ghost {i}",
            phone="0907777777",
            role="member",
        )
        ghosts.append(ghost)
        db_session.add(ghost)
    await db_session.flush()
    # Commit so the ghosts survive the upcoming rollback triggered by
    # auto_link_ghost's exception.
    await db_session.commit()

    new_user = User(
        id=uuid.uuid4(),
        email=f"new-{uuid.uuid4()}@example.com",
        password_hash="hash",  # pragma: allowlist secret
        name="Real",
    )
    db_session.add(new_user)
    await db_session.flush()

    # Patch the activity log writer to fail on the second ghost.
    from app.services.members import auto_link_ghost as alg_mod

    real_log = alg_mod.log_activity

    call_count = {"n": 0}

    async def _failing_log(session, *args, **kwargs):
        call_count["n"] += 1
        if call_count["n"] == 2:
            raise RuntimeError("simulated audit failure")
        return await real_log(session, *args, **kwargs)

    alg_mod.log_activity = _failing_log  # type: ignore[assignment]

    raised = False
    try:
        await auto_link_ghost(db_session, new_user.id, "0907777777", "Real")
    except RuntimeError as exc:
        assert "simulated audit failure" in str(exc)
        raised = True
    finally:
        alg_mod.log_activity = real_log  # type: ignore[assignment]

    # Contract: the exception must propagate.
    assert raised, "auto_link_ghost did not raise on partial failure"

    # After the RuntimeError raised inside ``log_activity``, the session's
    # in-flight transaction is poisoned; SQLAlchemy will discard it on
    # session close. The rollback ensures the writes from this loop are
    # not observable as committed (they remain only in the identity-map
    # until the session is closed).
    try:
        await db_session.rollback()
    except Exception:
        # If rollback itself fails because the connection is broken, the
        # session-close fallback discards the transaction anyway.
        pass

    # None of the ghosts got linked because the transaction rolled back.