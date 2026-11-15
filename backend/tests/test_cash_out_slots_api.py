"""HTTP coverage for participant slots on cash-outs.

A slot is one share unit: a participant with two slots owes twice the share
of a one-slot participant. These tests pin the public contract only — the
request payloads the API accepts, the ``slot_count`` / ``share_amount`` it
returns and persists, and the payloads it rejects without writing a row.

Invalid-slot rejection lives in the pydantic schemas, so every rejection is
a 422; the service returns 400 only for the shapes the schema cannot see.
"""

from __future__ import annotations

import contextlib
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from courtpay.database import get_db
from courtpay.main import app
from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.shared.dependencies import get_tenant_member

BASE = "/api/tenants/{tenant_id}/cash-outs"


@contextlib.asynccontextmanager
async def _api(db_session, member: TenantMember):
    """An HTTP client whose DB session and authenticated member are ours."""

    async def override_get_db():
        yield db_session

    async def override_get_tenant_member(tenant_id: uuid.UUID | None = None):
        return member

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


async def _group(db_session, member_count: int = 3) -> tuple[Tenant, list[TenantMember]]:
    """A tenant whose members are all participants; member 0 is the payer."""
    tenant = Tenant(
        id=uuid.uuid4(),
        name="Slots",
        invite_code=f"slots-{uuid.uuid4().hex[:10]}",
    )
    db_session.add(tenant)
    await db_session.flush()

    members = [
        TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            name=f"Member {index}",
            balance=0,
            role="owner" if index == 0 else "member",
        )
        for index in range(member_count)
    ]
    db_session.add_all(members)
    await db_session.flush()
    return tenant, members


def _line(
    members: list[TenantMember],
    slots: dict[uuid.UUID, int] | None = None,
    *,
    unit_price: int = 4000,
    description: str = "Court",
) -> dict:
    """One equal-split line item for every member, optionally slot-weighted."""
    item: dict = {
        "description": description,
        "quantity": 1,
        "unit_price": unit_price,
        "split_type": "equal",
        "participant_ids": [str(member.id) for member in members],
    }
    if slots is not None:
        item["participant_slots"] = {
            str(member_id): count for member_id, count in slots.items()
        }
    return item


def _create_payload(payer: TenantMember, line_items: list[dict]) -> dict:
    return {
        "paid_by": str(payer.id),
        "title": "Slots",
        "category": "booking",
        "line_items": line_items,
    }


def _splits_of(body: dict) -> dict[uuid.UUID, tuple[int, int]]:
    """The first line item's splits as ``member -> (slot_count, share_amount)``."""
    return {
        uuid.UUID(split["member_id"]): (split["slot_count"], split["share_amount"])
        for split in body["line_items"][0]["splits"]
    }


async def _stored_splits(
    db_session, cash_out_id: uuid.UUID
) -> dict[uuid.UUID, tuple[int, int]]:
    """The persisted splits as ``member -> (slot_count, share_amount)``.

    A plain query, not a re-read of the identity map: the service flushes but
    never commits, so the rows are visible to this session and freshly
    selected attributes reflect the write. Expiring the whole session here
    would also expire the caller's fixtures and make the next attribute read
    (``tenant.id``) attempt IO outside the greenlet.
    """
    rows = (
        await db_session.execute(
            select(CashOutLineSplit)
            .join(
                CashOutLineItem,
                CashOutLineSplit.cash_out_line_item_id == CashOutLineItem.id,
            )
            .where(CashOutLineItem.cash_out_id == cash_out_id)
        )
    ).scalars()
    return {row.member_id: (row.slot_count, row.share_amount) for row in rows}


async def _counts(db_session, tenant_id: uuid.UUID) -> tuple[int, int]:
    """How many cash-outs and splits this tenant owns right now.

    Counts are aggregate SQL, so they always read the database rather than
    the identity map and need no expiry.
    """
    cash_outs = (
        await db_session.execute(
            select(func.count())
            .select_from(CashOut)
            .where(CashOut.tenant_id == tenant_id)
        )
    ).scalar_one()
    splits = (
        await db_session.execute(
            select(func.count())
            .select_from(CashOutLineSplit)
            .join(
                CashOutLineItem,
                CashOutLineSplit.cash_out_line_item_id == CashOutLineItem.id,
            )
            .join(CashOut, CashOutLineItem.cash_out_id == CashOut.id)
            .where(CashOut.tenant_id == tenant_id)
        )
    ).scalar_one()
    return cash_outs, splits


@pytest.mark.asyncio
async def test_create_cash_out_with_weighted_slots(db_session):
    tenant, members = await _group(db_session, 3)
    payer, second, third = members
    payload = _create_payload(
        payer, [_line(members, {payer.id: 2, second.id: 1, third.id: 1})]
    )

    async with _api(db_session, payer) as client:
        response = await client.post(BASE.format(tenant_id=tenant.id), json=payload)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["total_amount"] == 4000

    line = body["line_items"][0]
    assert line["amount"] == 4000
    expected = {
        payer.id: (2, 2000),
        second.id: (1, 1000),
        third.id: (1, 1000),
    }
    assert _splits_of(body) == expected
    # The allocation is exhaustive: no VND is dropped or duplicated.
    assert sum(split["share_amount"] for split in line["splits"]) == line["amount"]

    assert await _stored_splits(db_session, uuid.UUID(body["id"])) == expected


@pytest.mark.asyncio
async def test_create_eleven_slots_across_ten_members_sums_to_the_line(db_session):
    tenant, members = await _group(db_session, 10)
    payer = members[0]
    slots = {member.id: 1 for member in members}
    slots[payer.id] = 2  # one participant brings a friend
    payload = _create_payload(payer, [_line(members, slots, unit_price=1000)])

    async with _api(db_session, payer) as client:
        response = await client.post(BASE.format(tenant_id=tenant.id), json=payload)

    assert response.status_code == 201, response.text
    body = response.json()
    line = body["line_items"][0]
    splits = _splits_of(body)

    assert len(splits) == 10
    assert splits[payer.id][0] == 2
    assert all(
        slot_count == 1
        for member, (slot_count, _) in splits.items()
        if member != payer.id
    )
    assert sum(share for _, share in splits.values()) == line["amount"] == 1000
    # Two slots means twice the one-slot share, up to the VND the largest
    # remainders absorb.
    assert abs(splits[payer.id][1] - 2 * splits[members[1].id][1]) <= 1


@pytest.mark.asyncio
async def test_update_line_items_with_slots_preserves_and_recomputes(db_session):
    tenant, members = await _group(db_session, 3)
    payer, second, third = members

    async with _api(db_session, payer) as client:
        created = await client.post(
            BASE.format(tenant_id=tenant.id),
            json=_create_payload(
                payer,
                [
                    _line(
                        members,
                        {payer.id: 2, second.id: 1, third.id: 1},
                        unit_price=3000,
                    )
                ],
            ),
        )
        assert created.status_code == 201, created.text
        cash_out_id = created.json()["id"]

        updated = await client.patch(
            f"{BASE.format(tenant_id=tenant.id)}/{cash_out_id}",
            json={
                "line_items": [
                    _line(
                        members,
                        {payer.id: 1, second.id: 1, third.id: 3},
                        unit_price=3000,
                        description="Updated court",
                    )
                ]
            },
        )

    assert updated.status_code == 200, updated.text
    body = updated.json()
    expected = {
        payer.id: (1, 600),
        second.id: (1, 600),
        third.id: (3, 1800),
    }
    assert body["line_items"][0]["amount"] == 3000
    assert _splits_of(body) == expected
    # The replacement persisted, not just the response body.
    assert await _stored_splits(db_session, uuid.UUID(cash_out_id)) == expected


def _slots_on_custom_split(members: list[TenantMember]) -> dict:
    return {
        "split_type": "custom",
        "custom_amounts": {str(member.id): 1000 for member in members},
        "participant_slots": {str(members[0].id): 2},
    }


INVALID_SLOT_CASES = [
    ("custom_split", _slots_on_custom_split),
    (
        "non_participant",
        lambda members: {"participant_slots": {str(uuid.uuid4()): 1}},
    ),
    (
        "zero",
        lambda members: {
            "participant_slots": {
                str(members[0].id): 0,
                str(members[1].id): 1,
            }
        },
    ),
    (
        "negative",
        lambda members: {
            "participant_slots": {
                str(members[0].id): -1,
                str(members[1].id): 1,
            }
        },
    ),
    (
        "over_total_cap",
        lambda members: {
            "participant_slots": {
                str(members[0].id): 1000,
                str(members[1].id): 1,
            }
        },
    ),
    (
        "over_single_cap",
        lambda members: {"participant_slots": {str(members[0].id): 1001}},
    ),
    ("malformed_list", lambda members: {"participant_slots": [2]}),
    ("malformed_scalar", lambda members: {"participant_slots": "two"}),
    (
        "malformed_nested",
        lambda members: {"participant_slots": {str(members[0].id): [1]}},
    ),
    (
        "fractional",
        lambda members: {"participant_slots": {str(members[0].id): 1.5}},
    ),
]
INVALID_SLOT_IDS = [case_id for case_id, _ in INVALID_SLOT_CASES]


@pytest.mark.parametrize(
    "mutate",
    [mutate for _, mutate in INVALID_SLOT_CASES],
    ids=INVALID_SLOT_IDS,
)
@pytest.mark.asyncio
async def test_create_rejects_invalid_participant_slots(db_session, mutate):
    tenant, members = await _group(db_session, 3)
    payer = members[0]
    item = _line(members)
    item.update(mutate(members))
    assert await _counts(db_session, tenant.id) == (0, 0)

    async with _api(db_session, payer) as client:
        response = await client.post(
            BASE.format(tenant_id=tenant.id),
            json=_create_payload(payer, [item]),
        )

    assert response.status_code == 422, response.text
    # A rejected payload writes nothing: no cash-out, no line, no split.
    assert await _counts(db_session, tenant.id) == (0, 0)


@pytest.mark.parametrize(
    "mutate",
    [mutate for _, mutate in INVALID_SLOT_CASES],
    ids=INVALID_SLOT_IDS,
)
@pytest.mark.asyncio
async def test_update_rejects_invalid_participant_slots_and_keeps_splits(
    db_session, mutate
):
    tenant, members = await _group(db_session, 3)
    payer, second, third = members
    original = {
        payer.id: (2, 2000),
        second.id: (1, 1000),
        third.id: (1, 1000),
    }

    async with _api(db_session, payer) as client:
        created = await client.post(
            BASE.format(tenant_id=tenant.id),
            json=_create_payload(
                payer,
                [_line(members, {payer.id: 2, second.id: 1, third.id: 1})],
            ),
        )
        assert created.status_code == 201, created.text
        cash_out_id = uuid.UUID(created.json()["id"])
        assert await _stored_splits(db_session, cash_out_id) == original

        item = _line(members)
        item.update(mutate(members))
        response = await client.patch(
            f"{BASE.format(tenant_id=tenant.id)}/{cash_out_id}",
            json={"line_items": [item]},
        )

    assert response.status_code == 422, response.text
    assert await _stored_splits(db_session, cash_out_id) == original
    # Still exactly the one cash-out and its three untouched splits.
    assert await _counts(db_session, tenant.id) == (1, 3)


@pytest.mark.asyncio
async def test_create_rejects_boolean_slot_count(db_session):
    """``True`` must not silently mean one slot.

    ``bool`` is an ``int`` subclass, so a loose ``dict[str, int]`` used to
    coerce ``True`` to 1 before the shared validator ran. The schema now
    types the map as ``dict[str, StrictInt]`` and rejects it outright.
    """
    tenant, members = await _group(db_session, 3)
    payer, second, _ = members
    item = _line(members)
    item["participant_slots"] = {
        str(payer.id): True,
        str(second.id): 1,
    }
    assert await _counts(db_session, tenant.id) == (0, 0)

    async with _api(db_session, payer) as client:
        response = await client.post(
            BASE.format(tenant_id=tenant.id),
            json=_create_payload(payer, [item]),
        )

    assert response.status_code == 422, response.text
    # Rejected before the service ran: nothing was written.
    assert await _counts(db_session, tenant.id) == (0, 0)


@pytest.mark.asyncio
async def test_create_without_participant_slots_defaults_every_slot_to_one(db_session):
    tenant, members = await _group(db_session, 3)
    payer = members[0]
    amount = 4001  # not divisible by three: the remainder still has to land
    payload = _create_payload(payer, [_line(members, None, unit_price=amount)])

    async with _api(db_session, payer) as client:
        response = await client.post(BASE.format(tenant_id=tenant.id), json=payload)

    assert response.status_code == 201, response.text
    body = response.json()
    splits = _splits_of(body)

    assert set(splits) == {member.id for member in members}
    assert {slot_count for slot_count, _ in splits.values()} == {1}
    shares = [share for _, share in splits.values()]
    assert sum(shares) == body["line_items"][0]["amount"] == amount
    assert max(shares) - min(shares) <= 1

    assert await _stored_splits(db_session, uuid.UUID(body["id"])) == splits
