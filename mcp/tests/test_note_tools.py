import uuid
import pytest
import pytest_asyncio

from courtpay_mcp.models.tenant import Tenant
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.models.cash_out import CashOut
from courtpay_mcp.models.cash_out_note import CashOutNote
from courtpay_mcp.tools import note_tools


@pytest_asyncio.fixture
async def tenant(db_session):
    t = Tenant(name="Test Club", invite_code="NOTETEST")
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def alice(db_session, tenant):
    m = TenantMember(
        tenant_id=tenant.id,
        name="Alice",
        role="owner",
        balance=0,
    )
    db_session.add(m)
    await db_session.flush()
    return m


@pytest_asyncio.fixture
async def bob(db_session, tenant):
    m = TenantMember(
        tenant_id=tenant.id,
        name="Bob",
        role="member",
        balance=0,
    )
    db_session.add(m)
    await db_session.flush()
    return m


@pytest_asyncio.fixture
async def cash_out(db_session, tenant, alice):
    co = CashOut(
        tenant_id=tenant.id,
        created_by=alice.id,
        paid_by=alice.id,
        title="Court fee",
        category="court",
        total_amount=240000,
        status="open",
    )
    db_session.add(co)
    await db_session.flush()
    return co


@pytest.mark.asyncio
async def test_add_list_delete_note_rbac(db_session, tenant, alice, bob, cash_out):
    # Dave is unrelated standard member
    dave = TenantMember(
        tenant_id=tenant.id,
        name="Dave",
        phone="0999000004",
        balance=0,
        role="member",
    )
    db_session.add(dave)
    await db_session.flush()

    # 1. Bob adds a note successfully
    res1 = await note_tools.add_note(
        db_session,
        tenant_id=str(tenant.id),
        cash_out_id=str(cash_out.id),
        author_name="Bob",
        content="This is Bob's comment",
        requester_member_id=str(bob.id),
    )
    assert res1["success"] is True

    # 2. Dave tries to forge a note as Bob -> Access denied
    with pytest.raises(ValueError, match="only add notes as yourself"):
        await note_tools.add_note(
            db_session,
            tenant_id=str(tenant.id),
            cash_out_id=str(cash_out.id),
            author_name="Bob",
            content="Fake comment",
            requester_member_id=str(dave.id),
        )

    # 3. List notes
    list_res = await note_tools.list_notes(db_session, str(tenant.id), str(cash_out.id))
    assert list_res["success"] is True
    notes = list_res["data"]["notes"]
    assert len(notes) == 1
    note_id = notes[0]["id"]
    assert notes[0]["content"] == "This is Bob's comment"

    # 4. Dave (unrelated) tries to delete Bob's note -> Access denied
    with pytest.raises(ValueError, match="only the author or admins/owners"):
        await note_tools.delete_note(
            db_session,
            tenant_id=str(tenant.id),
            note_id=note_id,
            requester_member_id=str(dave.id),
        )

    # 5. Alice (owner/admin) deletes Bob's note -> Success
    del_res = await note_tools.delete_note(
        db_session,
        tenant_id=str(tenant.id),
        note_id=note_id,
        requester_member_id=str(alice.id),
    )
    assert del_res["success"] is True

    # 6. Verify note is deleted
    list_res_empty = await note_tools.list_notes(db_session, str(tenant.id), str(cash_out.id))
    assert len(list_res_empty["data"]["notes"]) == 0


@pytest.mark.asyncio
async def test_notes_are_scoped_to_the_calling_tenant(
    db_session, tenant, bob, cash_out
):
    """A member of another tenant cannot read or delete this tenant's notes."""
    added = await note_tools.add_note(
        db_session,
        tenant_id=str(tenant.id),
        cash_out_id=str(cash_out.id),
        author_name="Bob",
        content="Private discussion",
        requester_member_id=str(bob.id),
    )
    assert added["success"] is True

    other_tenant = Tenant(name="Other Club", invite_code="OTHER123")
    db_session.add(other_tenant)
    await db_session.flush()
    mallory = TenantMember(
        tenant_id=other_tenant.id,
        name="Mallory",
        role="owner",
        balance=0,
    )
    db_session.add(mallory)
    await db_session.flush()

    # The expense id alone must not expose its notes to another tenant.
    with pytest.raises(ValueError, match="not found or access denied"):
        await note_tools.list_notes(db_session, str(other_tenant.id), str(cash_out.id))

    notes = (
        await note_tools.list_notes(db_session, str(tenant.id), str(cash_out.id))
    )["data"]["notes"]
    note_id = notes[0]["id"]

    # Deleting is not-found for another tenant, even for its owner.
    with pytest.raises(ValueError, match="Note not found"):
        await note_tools.delete_note(
            db_session,
            tenant_id=str(other_tenant.id),
            note_id=note_id,
            requester_member_id=str(mallory.id),
        )

    # The note survives for the owning tenant.
    remaining = (
        await note_tools.list_notes(db_session, str(tenant.id), str(cash_out.id))
    )["data"]["notes"]
    assert [n["id"] for n in remaining] == [note_id]
    assert remaining[0]["content"] == "Private discussion"
