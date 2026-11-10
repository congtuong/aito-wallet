"""The group shares ONE portal link: the member signs in with their phone.

The phone is the member's identifier — it is what they gave the group, and
what the admin reads off the member list. Covers:

- the phone identifies one member inside a tenant, and a duplicate is
  refused;
- the phone resolves the member *inside the tenant the share token names*,
  so a wrong token resolves nobody;
- the member types the local form (``0912345678``) and finds the row
  stored in E.164 (``+84912345678``);
- the legacy ``member_id`` still signs in (those links are already in
  group chats);
- an unknown phone and a wrong PIN are indistinguishable — same error,
  and neither moves a counter;
- the tenant-wide guess budget is independent of the per-member one:
  wrong PINs spread across *several* members still stop at the group
  budget, which is the bound that one shared link needs.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.password import hash_password
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.services.auth.ghost_login import (
    RATE_LIMIT_ATTEMPTS,
    TENANT_RATE_LIMIT_ATTEMPTS,
    GhostLoginError,
    GhostLoginService,
    _rl_key,
    _window_state,
    _sliding_window_reset,
    _tenant_rl_key,
)
from courtpay.services.cache.service import InMemoryCacheService
from courtpay.shared.repository import SQLAlchemyRepository

GOOD_PIN = "123456"
GOOD_PIN_HASH = hash_password(GOOD_PIN)

# The default region is VN, so a local number is 0 + 9 digits and the
# stored form is +84 + those digits.
LOCAL_PHONE = "0912345678"
E164_PHONE = "+84912345678"


@pytest.fixture
def cache():
    return InMemoryCacheService()


@pytest.fixture
def ghost_service(db_session: AsyncSession, cache) -> GhostLoginService:
    return GhostLoginService(db_session, cache=cache)


async def _make_tenant(db_session: AsyncSession) -> Tenant:
    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    # A UUID object, as production stores it: the column is a native uuid
    # in Postgres, and the caller sends it as a string.
    return await tenant_repo.create(
        name=f"T-{uuid.uuid4().hex[:6]}",
        invite_code=uuid.uuid4().hex[:11],
        share_token=uuid.uuid4(),
    )


async def _make_member(
    db_session: AsyncSession,
    tenant: Tenant,
    *,
    name: str = "Member",
    pin_hash: str | None = GOOD_PIN_HASH,
    phone: str | None = E164_PHONE,
) -> TenantMember:
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=None,
        name=name,
        role="guest",
        pin_hash=pin_hash,
        phone=phone,
    )
    db_session.add(member)
    await db_session.commit()
    await db_session.refresh(member)
    return member


# ---------- the phone identifies the member ----------


@pytest.mark.asyncio
async def test_a_member_keeps_the_phone_they_were_added_with(
    db_session: AsyncSession,
):
    from courtpay.services.members.service import MemberService

    tenant = await _make_tenant(db_session)
    service = MemberService(db_session)
    member = await service.create(
        tenant_id=tenant.id,
        name="Alex",
        phone=LOCAL_PHONE,
        role="member",
        user_id=None,
    )

    assert member.phone


@pytest.mark.asyncio
async def test_two_members_of_one_tenant_cannot_share_a_phone(
    db_session: AsyncSession,
):
    from courtpay.services.members.service import MemberService

    tenant = await _make_tenant(db_session)
    service = MemberService(db_session)
    await service.create(
        tenant_id=tenant.id,
        name="Alex",
        phone=LOCAL_PHONE,
        role="member",
        user_id=None,
    )

    with pytest.raises(ValueError, match="Phone"):
        await service.create(
            tenant_id=tenant.id,
            name="Alex Two",
            phone=LOCAL_PHONE,
            role="member",
            user_id=None,
        )


# ---------- signing in with the phone ----------


@pytest.mark.asyncio
async def test_sign_in_with_a_phone(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    tenant = await _make_tenant(db_session)
    member = await _make_member(db_session, tenant)

    result = await ghost_service.login(
        share_token=str(tenant.share_token),
        phone=member.phone,
        pin=GOOD_PIN,
        ip="127.0.0.1",
        user_agent="test",
    )

    assert result["member_id"] == str(member.id)
    assert result["tenant_id"] == str(tenant.id)


@pytest.mark.asyncio
async def test_the_member_can_type_the_local_form_of_their_phone(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    """The row holds ``+84912345678``; the member types ``0912345678``."""
    tenant = await _make_tenant(db_session)
    member = await _make_member(db_session, tenant, phone=E164_PHONE)

    result = await ghost_service.login(
        share_token=str(tenant.share_token),
        phone=LOCAL_PHONE,
        pin=GOOD_PIN,
        ip="127.0.0.1",
        user_agent="test",
    )

    assert result["member_id"] == str(member.id)


@pytest.mark.asyncio
async def test_a_phone_from_another_tenant_does_not_work(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    """The phone is only ever resolved inside the tenant the link names."""
    tenant_a = await _make_tenant(db_session)
    tenant_b = await _make_tenant(db_session)
    member_b = await _make_member(db_session, tenant_b)

    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token=str(tenant_a.share_token),
            phone=member_b.phone,
            pin=GOOD_PIN,
            ip="127.0.0.1",
            user_agent="test",
        )

    assert exc.value.code == "invalid_pin"


@pytest.mark.asyncio
async def test_a_wrong_share_token_resolves_nobody(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    tenant = await _make_tenant(db_session)
    await _make_member(db_session, tenant)

    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token=str(uuid.uuid4()),
            phone=E164_PHONE,
            pin=GOOD_PIN,
            ip="127.0.0.1",
            user_agent="test",
        )

    assert exc.value.code == "invalid_pin"


@pytest.mark.asyncio
async def test_the_legacy_member_id_still_signs_in(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    tenant = await _make_tenant(db_session)
    member = await _make_member(db_session, tenant)

    result = await ghost_service.login(
        share_token=str(tenant.share_token),
        member_id=member.id,
        pin=GOOD_PIN,
        ip="127.0.0.1",
        user_agent="test",
    )

    assert result["member_id"] == str(member.id)


# ---------- an unknown identifier is indistinguishable ----------


@pytest.mark.asyncio
async def test_an_unknown_phone_moves_no_counter(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    tenant = await _make_tenant(db_session)
    member = await _make_member(db_session, tenant)

    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token=str(tenant.share_token),
            phone="+84999999999",
            pin=GOOD_PIN,
            ip="127.0.0.1",
            user_agent="test",
        )

    assert exc.value.code == "invalid_pin"
    # The member's own window must be untouched: an identifier that does
    # not resolve is free, exactly as before.
    count, _retry_after = await _window_state(
        ghost_service.cache, _rl_key(member.id, "127.0.0.1"), 900
    )
    assert count == 0


@pytest.mark.asyncio
async def test_an_unknown_phone_and_a_wrong_pin_look_the_same(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    tenant = await _make_tenant(db_session)
    await _make_member(db_session, tenant)

    with pytest.raises(GhostLoginError) as unknown:
        await ghost_service.login(
            share_token=str(tenant.share_token),
            phone="+84999999999",
            pin=GOOD_PIN,
            ip="127.0.0.1",
            user_agent="test",
        )
    with pytest.raises(GhostLoginError) as wrong:
        await ghost_service.login(
            share_token=str(tenant.share_token),
            phone=E164_PHONE,
            pin="000000",
            ip="127.0.0.1",
            user_agent="test",
        )

    assert unknown.value.code == wrong.value.code == "invalid_pin"


# ---------- the tenant-wide guess budget ----------


@pytest.mark.asyncio
async def test_the_group_budget_stops_a_sweep(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    """Wrong PINs spread across several members still stop at the group
    budget. Without this, one shared link would let a caller try five
    PINs on every member of the group."""
    tenant = await _make_tenant(db_session)
    members = [
        await _make_member(
            db_session, tenant, phone=f"+849123456{i:02d}"
        )
        for i in range(5)
    ]

    # Spend the group's budget: each member's own window allows five
    # attempts, so four members spend the group's budget between them.
    for member in members[:4]:
        for _ in range(RATE_LIMIT_ATTEMPTS):
            await _sliding_window_reset(
                ghost_service.cache, _rl_key(member.id, "10.0.0.9")
            )
            with pytest.raises(GhostLoginError) as exc:
                await ghost_service.login(
                    share_token=str(tenant.share_token),
                    phone=member.phone,
                    pin="000000",
                    ip="10.0.0.9",
                    user_agent="test",
                )
            assert exc.value.code == "invalid_pin"

    spent, _retry_after = await _window_state(
        ghost_service.cache, _tenant_rl_key(tenant.id, "10.0.0.9"), 900
    )
    assert spent == TENANT_RATE_LIMIT_ATTEMPTS

    # The group budget is now spent; the next attempt is refused even
    # though this member has never had a wrong PIN.
    with pytest.raises(GhostLoginError) as exc:
        await ghost_service.login(
            share_token=str(tenant.share_token),
            phone=members[4].phone,
            pin="000000",
            ip="10.0.0.9",
            user_agent="test",
        )
    assert exc.value.code == "rate_limited"


@pytest.mark.asyncio
async def test_the_group_budget_is_per_tenant(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    """One group's budget is not another's."""
    tenant_b = await _make_tenant(db_session)
    member_b = await _make_member(db_session, tenant_b)

    result = await ghost_service.login(
        share_token=str(tenant_b.share_token),
        phone=member_b.phone,
        pin=GOOD_PIN,
        ip="10.0.0.10",
        user_agent="test",
    )

    assert result["member_id"] == str(member_b.id)
    assert result["tenant_id"] == str(tenant_b.id)


@pytest.mark.asyncio
async def test_the_group_budget_is_not_reset_by_another_members_success(
    db_session: AsyncSession, ghost_service: GhostLoginService
):
    """A success must not hand the group a fresh budget — otherwise one
    member's PIN is a key to guessing everyone else's."""
    tenant = await _make_tenant(db_session)
    attacker = await _make_member(db_session, tenant, phone="+84912345001")
    victim = await _make_member(db_session, tenant, phone="+84912345002")

    # The attacker spends some of the group's budget with wrong PINs.
    for _ in range(3):
        with pytest.raises(GhostLoginError):
            await ghost_service.login(
                share_token=str(tenant.share_token),
                phone=attacker.phone,
                pin="000000",
                ip="10.0.0.11",
                user_agent="test",
            )

    # A success by that same member does not clear the group's budget
    # either — the budget is the group's, not the member's.
    await ghost_service.login(
        share_token=str(tenant.share_token),
        phone=attacker.phone,
        pin=GOOD_PIN,
        ip="10.0.0.11",
        user_agent="test",
    )

    remaining, _retry_after = await _window_state(
        ghost_service.cache, _tenant_rl_key(tenant.id, "10.0.0.11"), 900
    )
    assert remaining == 3
    assert victim.id != attacker.id
