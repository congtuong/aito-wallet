"""Tests for multi-tenant Telegram auth (TDD - RED phase)."""
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.telegram_bot.auth import (
    get_linked_member,
    get_user_tenants,
    set_active_tenant,
    set_active_session,
)


# --- get_linked_member with active_tenant_id ---


@pytest.mark.asyncio
async def test_get_linked_member_uses_active_tenant(
    db_session: AsyncSession,
) -> None:
    """When active_tenant_id is set, return membership for that tenant only."""
    from courtpay_agents.models.telegram_link import TelegramLink
    from courtpay_agents.models.tenant_member import TenantMember

    user_id = uuid.uuid4()
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()

    # User belongs to two tenants
    member_a = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_a, user_id=user_id,
        name="User A", role="member", balance=0,
    )
    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_b, user_id=user_id,
        name="User B", role="admin", balance=0,
    )
    db_session.add_all([member_a, member_b])
    await db_session.flush()

    # Telegram link with active_tenant_id = tenant_b
    link = TelegramLink(
        user_id=user_id,
        telegram_chat_id="123",
        telegram_user_id="123",
        active_tenant_id=tenant_b,
    )
    db_session.add(link)
    await db_session.flush()

    result = await get_linked_member(db_session, 123)

    assert result is not None
    assert result["tenant_id"] == tenant_b
    assert result["member_name"] == "User B"
    assert result["link"] is not None


@pytest.mark.asyncio
async def test_get_linked_member_fallback_when_no_active_tenant(
    db_session: AsyncSession,
) -> None:
    """When active_tenant_id is NULL, return first membership (backward compat)."""
    from courtpay_agents.models.telegram_link import TelegramLink
    from courtpay_agents.models.tenant_member import TenantMember

    user_id = uuid.uuid4()
    tenant_a = uuid.uuid4()

    member_a = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_a, user_id=user_id,
        name="User A", role="member", balance=0,
    )
    db_session.add(member_a)
    await db_session.flush()

    link = TelegramLink(
        user_id=user_id,
        telegram_chat_id="456",
        telegram_user_id="456",
        active_tenant_id=None,
    )
    db_session.add(link)
    await db_session.flush()

    result = await get_linked_member(db_session, 456)

    assert result is not None
    assert result["tenant_id"] == tenant_a


# --- get_user_tenants ---


@pytest.mark.asyncio
async def test_get_user_tenants_returns_all_tenants(
    db_session: AsyncSession,
) -> None:
    """Returns all tenants a Telegram user belongs to."""
    from courtpay_agents.models.telegram_link import TelegramLink
    from courtpay_agents.models.tenant_member import TenantMember
    from courtpay_agents.models.tenant import Tenant

    user_id = uuid.uuid4()
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()

    t_a = Tenant(id=tenant_a, name="Club A", invite_code="code_a")
    t_b = Tenant(id=tenant_b, name="Club B", invite_code="code_b")
    db_session.add_all([t_a, t_b])
    await db_session.flush()

    member_a = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_a, user_id=user_id,
        name="User", role="member", balance=0,
    )
    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_b, user_id=user_id,
        name="User", role="admin", balance=0,
    )
    db_session.add_all([member_a, member_b])
    await db_session.flush()

    link = TelegramLink(
        user_id=user_id,
        telegram_chat_id="789",
        telegram_user_id="789",
    )
    db_session.add(link)
    await db_session.flush()

    tenants = await get_user_tenants(db_session, 789)

    assert len(tenants) == 2
    tenant_names = {t["tenant_name"] for t in tenants}
    assert tenant_names == {"Club A", "Club B"}


@pytest.mark.asyncio
async def test_get_user_tenants_empty_when_not_linked(
    db_session: AsyncSession,
) -> None:
    """Returns empty list when user has no Telegram link."""
    tenants = await get_user_tenants(db_session, 99999)
    assert tenants == []


# --- set_active_tenant ---


@pytest.mark.asyncio
async def test_set_active_tenant_updates_link(
    db_session: AsyncSession,
) -> None:
    """Sets active_tenant_id and resets active_session_id."""
    from courtpay_agents.models.telegram_link import TelegramLink

    link = TelegramLink(
        user_id=uuid.uuid4(),
        telegram_chat_id="100",
        telegram_user_id="100",
    )
    db_session.add(link)
    await db_session.flush()

    new_tenant = uuid.uuid4()
    await set_active_tenant(db_session, link, new_tenant)

    assert link.active_tenant_id == new_tenant
    assert link.active_session_id is None


# --- set_active_session ---


@pytest.mark.asyncio
async def test_set_active_session_updates_link(
    db_session: AsyncSession,
) -> None:
    """Sets active_session_id on the link."""
    from courtpay_agents.models.telegram_link import TelegramLink

    link = TelegramLink(
        user_id=uuid.uuid4(),
        telegram_chat_id="200",
        telegram_user_id="200",
    )
    db_session.add(link)
    await db_session.flush()

    new_session = uuid.uuid4()
    await set_active_session(db_session, link, new_session)

    assert link.active_session_id == new_session
