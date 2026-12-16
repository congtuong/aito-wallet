"""TDD tests for transfer tools — structured JSON responses."""

import uuid
import pytest
from sqlalchemy import select
from courtpay_mcp.tools.transfer_tools import (
    create_transfer,
    list_transfers,
    delete_transfer,
    get_open_transfers_by_status,
)


@pytest.mark.asyncio
async def test_create_transfer_returns_structured(db_session):
    """create_transfer returns {success, message, data: {transfer_id, ...}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    sender = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    receiver = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([sender, receiver])
    await db_session.flush()

    # Top-up balances
    for member, amt in [(sender, 100000), (receiver, 50000)]:
        db_session.add(
            Transfer(
                tenant_id=tenant.id,
                from_member_id=None,
                to_member_id=member.id,
                amount=amt,
                status="completed",
                source="manual",
                created_by=member.id,
            )
        )
    await db_session.flush()

    from courtpay_mcp.services.balance import recalculate

    await recalculate(db_session, sender.id)
    await recalculate(db_session, receiver.id)
    await db_session.refresh(sender)
    await db_session.refresh(receiver)

    result = await create_transfer(
        db_session,
        str(tenant.id),
        "Alice",
        "Bob",
        50000,
        "Payment for share",
        "Alice",
    )

    assert result["success"] is True
    assert "transfer_id" in result["data"]
    assert result["data"]["from_name"] == "Alice"
    assert result["data"]["to_name"] == "Bob"
    assert result["data"]["amount"] == 50000
    assert result["data"]["description"] == "Payment for share"
    # A member-recording tool never creates an already-settled transfer.
    assert result["data"]["status"] == "pending"

    # Verify DB state
    stmt = select(Transfer).where(
        Transfer.tenant_id == tenant.id,
        Transfer.from_member_id == sender.id,
        Transfer.to_member_id == receiver.id,
    )
    transfers = list((await db_session.execute(stmt)).scalars().all())
    assert len(transfers) == 1
    assert transfers[0].amount == 50000
    assert transfers[0].status == "pending"


@pytest.mark.asyncio
async def test_payer_cannot_settle_their_own_topup(db_session):
    """A topup's to_member is its payer; only an admin may settle it."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.tools.transfer_tools import update_transfer

    tenant = Tenant(name="Topup Guard", invite_code="TOPUP123")
    db_session.add(tenant)
    await db_session.flush()

    payer = TenantMember(tenant_id=tenant.id, name="Payer", balance=0)
    admin = TenantMember(tenant_id=tenant.id, name="Admin", role="admin", balance=0)
    db_session.add_all([payer, admin])
    await db_session.flush()

    topup = Transfer(
        tenant_id=tenant.id,
        from_member_id=None,
        to_member_id=payer.id,
        amount=100_000,
        status="pending",
        source="manual",
        created_by=payer.id,
    )
    db_session.add(topup)
    await db_session.flush()

    with pytest.raises(ValueError, match="only an admin can settle a topup"):
        await update_transfer(
            db_session,
            str(tenant.id),
            str(topup.id),
            status="completed",
            requester_member_id=str(payer.id),
        )

    result = await update_transfer(
        db_session,
        str(tenant.id),
        str(topup.id),
        status="completed",
        requester_member_id=str(admin.id),
    )
    assert result["data"]["status"] == "completed"


@pytest.mark.asyncio
async def test_list_transfers_returns_structured(db_session):
    """list_transfers returns {success, message, data: {transfers: [...]}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    sender = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    receiver = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([sender, receiver])
    await db_session.flush()

    await create_transfer(
        db_session, str(tenant.id), "Alice", "Bob", 50000, "First", "Alice"
    )
    await create_transfer(
        db_session, str(tenant.id), "Alice", "Bob", 30000, "Second", "Alice"
    )

    result = await list_transfers(db_session, str(tenant.id))

    assert result["success"] is True
    assert len(result["data"]["transfers"]) == 2
    t1 = result["data"]["transfers"][0]
    assert t1["from_name"] == "Alice"
    assert t1["to_name"] == "Bob"
    assert t1["amount"] == 50000
    assert t1["description"] == "First"
    assert "id" in t1


@pytest.mark.asyncio
async def test_list_transfers_empty(db_session):
    """list_transfers on empty tenant returns success with empty list."""
    from courtpay_mcp.models.tenant import Tenant

    tenant = Tenant(name="Empty Court", invite_code="EMPTY1")
    db_session.add(tenant)
    await db_session.flush()

    result = await list_transfers(db_session, str(tenant.id))

    assert result["success"] is True
    assert result["data"]["transfers"] == []


@pytest.mark.asyncio
async def test_delete_transfer_returns_structured(db_session):
    """delete_transfer returns {success, message, data: {transfer_id, deleted}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    sender = TenantMember(tenant_id=tenant.id, name="Alice", balance=0, role="member")
    receiver = TenantMember(tenant_id=tenant.id, name="Bob", balance=0, role="member")
    admin = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0, role="admin")
    db_session.add_all([sender, receiver, admin])
    await db_session.flush()

    # Top-up
    db_session.add(
        Transfer(
            tenant_id=tenant.id,
            from_member_id=None,
            to_member_id=sender.id,
            amount=100000,
            status="completed",
            source="manual",
            created_by=sender.id,
        )
    )
    await db_session.flush()

    from courtpay_mcp.services.balance import recalculate

    await recalculate(db_session, sender.id)
    await db_session.refresh(sender)

    created = await create_transfer(
        db_session,
        str(tenant.id),
        "Alice",
        "Bob",
        50000,
        "To delete",
        "Alice",
    )
    transfer_id = created["data"]["transfer_id"]

    # 1. Test unauthorized deletion (member trying to delete)
    with pytest.raises(ValueError, match="Access denied: only admins or owners"):
        await delete_transfer(
            db_session, str(tenant.id), transfer_id, requester_member_id=str(sender.id)
        )

    # 2. Test authorized deletion (admin trying to delete)
    result = await delete_transfer(
        db_session, str(tenant.id), transfer_id, requester_member_id=str(admin.id)
    )

    assert result["success"] is True
    assert result["data"]["transfer_id"] == transfer_id
    assert result["data"]["deleted"] is True


@pytest.mark.asyncio
async def test_delete_transfer_not_found(db_session):
    """delete_transfer raises ValueError for missing transfer."""
    from courtpay_mcp.models.tenant import Tenant

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    with pytest.raises(ValueError, match="not found"):
        await delete_transfer(db_session, str(tenant.id), str(uuid.uuid4()))


@pytest.mark.asyncio
async def test_get_open_transfers_by_status_returns_structured(db_session):
    """Returns {success, message, data: {pending, progressing, partially_paid, total_open}}."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    result = await get_open_transfers_by_status(db_session, str(tenant.id))

    assert result["success"] is True
    assert "pending" in result["data"]
    assert "progressing" in result["data"]
    assert "total_open" in result["data"]
    assert result["data"]["pending"]["count"] == 0
    assert result["data"]["pending"]["total"] == 0


@pytest.mark.asyncio
async def test_get_open_transfers_by_status_counts_every_open_status(db_session):
    """Per-transfer totals: pending + progressing + partially paid leftovers.

    A partially paid 100k transfer with 60k paid still holds 40k open. This
    tool counts transfers one by one; netting a pair is get_pairwise_debts'
    job, so no netted balance figure belongs in this payload.
    """
    import uuid as _uuid

    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=-40000)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=40000)
    db_session.add_all([alice, bob])
    await db_session.flush()

    db_session.add_all(
        [
            Transfer(
                tenant_id=tenant.id, from_member_id=alice.id, to_member_id=bob.id,
                amount=100000, paid_amount=60000, status="partially_paid",
                source="manual", created_by=alice.id,
            ),
            Transfer(
                tenant_id=tenant.id, from_member_id=alice.id, to_member_id=bob.id,
                amount=70000, paid_amount=0, status="pending",
                source="manual", created_by=alice.id,
            ),
            Transfer(
                tenant_id=tenant.id, from_member_id=alice.id, to_member_id=bob.id,
                amount=50000, paid_amount=0, status="cancelled",
                source="manual", created_by=alice.id,
            ),
            Transfer(
                tenant_id=tenant.id, from_member_id=alice.id, to_member_id=bob.id,
                amount=30000, paid_amount=0, status="progressing",
                source="manual", created_by=alice.id,
            ),
        ]
    )
    await db_session.flush()

    result = await get_open_transfers_by_status(db_session, str(tenant.id))

    data = result["data"]
    assert data["partially_paid"] == {"count": 1, "total": 40000}
    assert data["pending"]["total"] == 70000
    assert data["progressing"]["total"] == 30000
    # 140000 open, not the cancelled 50000, and no netted figure in this payload.
    assert data["total_open"] == 140000
    assert "total_owed" not in data and "net_deficit" not in data


@pytest.mark.asyncio
async def test_create_transfer_sender_not_found(db_session):
    """create_transfer raises ValueError for unknown sender."""
    from courtpay_mcp.models.tenant import Tenant

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    with pytest.raises(ValueError, match="Sender"):
        await create_transfer(
            db_session,
            str(tenant.id),
            "Ghost",
            "Bob",
            50000,
        )


@pytest.mark.asyncio
async def test_list_transfers_filter_by_status(db_session):
    """list_transfers filters by status."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    sender = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    receiver = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([sender, receiver])
    await db_session.flush()

    # The tool creates a pending transfer.
    await create_transfer(
        db_session, str(tenant.id), "Alice", "Bob", 50000, "Test", "Alice"
    )

    # Plus a row that is genuinely settled.
    settled = Transfer(
        tenant_id=tenant.id,
        from_member_id=sender.id,
        to_member_id=receiver.id,
        amount=30000,
        status="completed",
        source="manual",
        created_by=sender.id,
    )
    db_session.add(settled)
    await db_session.flush()

    # Filter by completed
    result = await list_transfers(db_session, str(tenant.id), status="completed")
    assert result["success"] is True
    assert len(result["data"]["transfers"]) == 1
    assert result["data"]["transfers"][0]["amount"] == 30000

    # Filter by pending
    result = await list_transfers(db_session, str(tenant.id), status="pending")
    assert len(result["data"]["transfers"]) == 1
    assert result["data"]["transfers"][0]["amount"] == 50000


@pytest.mark.asyncio
async def test_list_transfers_filter_by_member(db_session):
    """list_transfers filters by from_name/to_name."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    charlie = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([alice, bob, charlie])
    await db_session.flush()

    # Top-up Alice
    from courtpay_mcp.models.transfer import Transfer

    db_session.add(
        Transfer(
            tenant_id=tenant.id,
            from_member_id=None,
            to_member_id=alice.id,
            amount=200000,
            status="completed",
            source="manual",
            created_by=alice.id,
        )
    )
    await db_session.flush()

    from courtpay_mcp.services.balance import recalculate

    await recalculate(db_session, alice.id)

    await create_transfer(
        db_session, str(tenant.id), "Alice", "Bob", 50000, "AB", "Alice"
    )
    await create_transfer(
        db_session, str(tenant.id), "Alice", "Charlie", 30000, "AC", "Alice"
    )

    # Filter by from_name
    result = await list_transfers(db_session, str(tenant.id), from_name="Alice")
    assert result["success"] is True
    from_alice = result["data"]["transfers"]
    assert len(from_alice) == 2

    # Filter by to_name
    result = await list_transfers(db_session, str(tenant.id), to_name="Bob")
    assert len(result["data"]["transfers"]) == 1
    assert result["data"]["transfers"][0]["to_name"] == "Bob"


@pytest.mark.asyncio
async def test_list_transfers_unknown_name_filter_fails(db_session):
    """An unresolved name filter must fail, never list every transfer.

    This is the guard behind "QR for <person>": if the name is a typo,
    the agent must see an error, not a full transfer list it could turn
    into one QR per member.
    """
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    db_session.add(
        Transfer(
            tenant_id=tenant.id,
            from_member_id=None,
            to_member_id=alice.id,
            amount=200000,
            status="completed",
            source="manual",
            created_by=alice.id,
        )
    )
    await db_session.flush()

    from courtpay_mcp.services.balance import recalculate

    await recalculate(db_session, alice.id)

    await create_transfer(
        db_session, str(tenant.id), "Alice", "Bob", 50000, "AB", "Alice"
    )

    result = await list_transfers(db_session, str(tenant.id), to_name="Nobody")
    assert result["success"] is False
    assert "not found" in result["message"].lower()
    assert result["data"] is None

    result = await list_transfers(db_session, str(tenant.id), from_name="Nobody")
    assert result["success"] is False
    assert "not found" in result["message"].lower()


@pytest.mark.asyncio
async def test_update_transfer_happy_path_and_rbac(db_session):
    """Update RBAC: payer edits text only, receiver approves, admin settles.

    The payer must not be able to settle or shrink their own debt — that is
    the accountant's signature the payment review flow exists to collect.
    """
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.services.balance import recalculate
    from courtpay_mcp.tools.transfer_tools import update_transfer

    tenant = Tenant(name="Test Transfer RBAC", invite_code="TRBAC12")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", role="owner", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", role="member", balance=100000)
    charlie = TenantMember(
        tenant_id=tenant.id, name="Charlie", role="member", balance=0
    )
    dave = TenantMember(tenant_id=tenant.id, name="Dave", role="member", balance=0)
    db_session.add_all([alice, bob, charlie, dave])
    await db_session.flush()

    db_session.add(
        Transfer(
            tenant_id=tenant.id,
            from_member_id=None,
            to_member_id=bob.id,
            amount=100000,
            status="completed",
            source="manual",
            created_by=bob.id,
        )
    )
    await db_session.flush()
    await recalculate(db_session, bob.id)

    created = await create_transfer(
        db_session,
        str(tenant.id),
        "Bob",
        "Charlie",
        40000,
        "Original desc",
        "Bob",
        requester_member_id=str(bob.id),
    )
    transfer_id = created["data"]["transfer_id"]

    # 1. Dave (unrelated) cannot touch it.
    with pytest.raises(ValueError, match="only the sender, receiver, or admins/owners"):
        await update_transfer(
            db_session,
            str(tenant.id),
            transfer_id,
            amount=50000,
            requester_member_id=str(dave.id),
        )

    # 2. The payer may edit the description, and nothing that moves money.
    res1 = await update_transfer(
        db_session,
        str(tenant.id),
        transfer_id,
        description="Bob updated this",
        requester_member_id=str(bob.id),
    )
    assert res1["success"] is True
    assert res1["data"]["description"] == "Bob updated this"

    with pytest.raises(ValueError, match="only admins/owners can change"):
        await update_transfer(
            db_session,
            str(tenant.id),
            transfer_id,
            amount=1,
            requester_member_id=str(bob.id),
        )

    with pytest.raises(ValueError, match="only the receiver can approve"):
        await update_transfer(
            db_session,
            str(tenant.id),
            transfer_id,
            status="completed",
            requester_member_id=str(bob.id),
        )

    # 3. Only the owner may reopen the record into a live debt.
    reopened = await update_transfer(
        db_session,
        str(tenant.id),
        transfer_id,
        amount=50000,
        status="pending",
        requester_member_id=str(alice.id),
    )
    assert reopened["data"]["status"] == "pending"

    await db_session.refresh(bob)
    await db_session.refresh(charlie)
    assert bob.balance == 50000
    assert charlie.balance == 50000

    # 4. Charlie (receiver) approves the debt once he physically has the cash.
    res2 = await update_transfer(
        db_session,
        str(tenant.id),
        transfer_id,
        status="completed",
        requester_member_id=str(charlie.id),
    )
    assert res2["success"] is True
    assert res2["data"]["status"] == "completed"

    await db_session.refresh(bob)
    await db_session.refresh(charlie)
    assert bob.balance == 100000
    assert charlie.balance == 0

    # 5. The receiver cannot reopen a settled transfer either.
    with pytest.raises(ValueError, match="Cannot .* a transfer with status"):
        await update_transfer(
            db_session,
            str(tenant.id),
            transfer_id,
            status="pending",
            requester_member_id=str(charlie.id),
        )
