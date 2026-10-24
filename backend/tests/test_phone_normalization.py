"""Model ``@validates`` ensures phone is stored in E.164 form.

The validator runs every time an ORM attribute is assigned, so writes
through repositories, fixtures, and direct construction all collapse
free-form input to canonical ``+84xxxxxxxxx`` (or ``NULL``).
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User


@pytest.mark.asyncio
async def test_user_phone_already_e164_passthrough(db_session: AsyncSession):
    user = User(
        id=uuid.uuid4(),
        email="alice@example.com",
        password_hash="hash",  # pragma: allowlist secret
        phone="+84912345678",
    )
    assert user.phone == "+84912345678"


@pytest.mark.asyncio
async def test_user_phone_raw_form_normalized(db_session: AsyncSession):
    user = User(
        id=uuid.uuid4(),
        email="bob@example.com",
        password_hash="hash",  # pragma: allowlist secret
        phone="0912345678",
    )
    assert user.phone == "+84912345678"


@pytest.mark.asyncio
async def test_user_phone_with_separators(db_session: AsyncSession):
    user = User(
        id=uuid.uuid4(),
        email="carol@example.com",
        password_hash="hash",  # pragma: allowlist secret
        phone="091 234 5678",
    )
    assert user.phone == "+84912345678"


@pytest.mark.asyncio
async def test_user_phone_unparseable_collapsed_to_null(db_session: AsyncSession):
    user = User(
        id=uuid.uuid4(),
        email="dave@example.com",
        password_hash="hash",  # pragma: allowlist secret
        phone="not-a-phone",
    )
    assert user.phone is None


@pytest.mark.asyncio
async def test_user_phone_empty_string_collapsed_to_null(db_session: AsyncSession):
    user = User(
        id=uuid.uuid4(),
        email="eve@example.com",
        password_hash="hash",  # pragma: allowlist secret
        phone="",
    )
    assert user.phone is None


@pytest.mark.asyncio
async def test_user_phone_none_preserved(db_session: AsyncSession):
    user = User(
        id=uuid.uuid4(),
        email="frank@example.com",
        password_hash="hash",  # pragma: allowlist secret
        phone=None,
    )
    assert user.phone is None


@pytest.mark.asyncio
async def test_user_phone_setter_normalizes_each_assignment(db_session: AsyncSession):
    user = User(
        id=uuid.uuid4(),
        email="grace@example.com",
        password_hash="hash",  # pragma: allowlist secret
    )
    user.phone = "0987654321"
    assert user.phone == "+84987654321"
    user.phone = "+1 (415) 555-0100"
    assert user.phone == "+14155550100"


@pytest.mark.asyncio
async def test_tenant_member_phone_normalized(db_session: AsyncSession):
    tenant = Tenant(
        id=uuid.uuid4(),
        name="Club",
        invite_code="inv-" + uuid.uuid4().hex[:8],
    )
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Henry",
        phone="0912345678",
        role="member",
    )
    assert member.phone == "+84912345678"


@pytest.mark.asyncio
async def test_tenant_member_phone_unparseable_collapsed(db_session: AsyncSession):
    tenant = Tenant(
        id=uuid.uuid4(),
        name="Club2",
        invite_code="inv-" + uuid.uuid4().hex[:8],
    )
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Ivy",
        phone="abc",
        role="member",
    )
    assert member.phone is None
