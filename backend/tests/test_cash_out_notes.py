import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut
from courtpay.models.cash_out_note import CashOutNote
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cash_outs.notes_service import NotesService


@pytest.mark.asyncio
async def test_add_note(db_session: AsyncSession):
    """Create a note linked to a cash out."""
    # Setup: Create tenant, member, and cash out
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Test Member",
        balance=0,
    )
    db_session.add(member)

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Test Cash Out",
        category="equipment",
        total_amount=10000,
        status="open",
    )
    db_session.add(cash_out)
    await db_session.flush()

    # Test: Add a note
    service = NotesService(db_session)
    note = await service.add_note(
        cash_out_id=cash_out.id,
        author_member_id=member.id,
        content="This is a test note",
    )

    # Verify
    assert note.id is not None
    assert note.cash_out_id == cash_out.id
    assert note.author_member_id == member.id
    assert note.content == "This is a test note"
    assert note.attachment_url is None
    assert note.created_at is not None


@pytest.mark.asyncio
async def test_add_note_with_attachment(db_session: AsyncSession):
    """Create a note with an attachment URL."""
    # Setup
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Test Member",
        balance=0,
    )
    db_session.add(member)

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Test Cash Out",
        category="equipment",
        total_amount=10000,
        status="open",
    )
    db_session.add(cash_out)
    await db_session.flush()

    # Test: Add note with attachment
    service = NotesService(db_session)
    note = await service.add_note(
        cash_out_id=cash_out.id,
        author_member_id=member.id,
        content="Note with receipt",
        attachment_url="https://example.com/receipt.pdf",
    )

    # Verify
    assert note.content == "Note with receipt"
    assert note.attachment_url == "https://example.com/receipt.pdf"


@pytest.mark.asyncio
async def test_list_notes_by_cash_out(db_session: AsyncSession):
    """List notes for a cash out, ordered by created_at."""
    # Setup
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Test Member",
        balance=0,
    )
    db_session.add(member)

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Test Cash Out",
        category="equipment",
        total_amount=10000,
        status="open",
    )
    db_session.add(cash_out)
    await db_session.flush()

    # Create multiple notes
    service = NotesService(db_session)
    note1 = await service.add_note(
        cash_out_id=cash_out.id,
        author_member_id=member.id,
        content="First note",
    )
    note2 = await service.add_note(
        cash_out_id=cash_out.id,
        author_member_id=member.id,
        content="Second note",
    )
    note3 = await service.add_note(
        cash_out_id=cash_out.id,
        author_member_id=member.id,
        content="Third note",
    )

    # Test: List notes
    notes, total = await service.list_notes(cash_out_id=cash_out.id)

    # Verify: All notes should be returned (ordered by created_at descending)
    assert len(notes) == 3
    note_ids = {n.id for n in notes}
    assert note_ids == {note1.id, note2.id, note3.id}
    note_contents = [n.content for n in notes]
    assert "First note" in note_contents
    assert "Second note" in note_contents
    assert "Third note" in note_contents


@pytest.mark.asyncio
async def test_list_notes_empty(db_session: AsyncSession):
    """List notes when none exist."""
    # Setup
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)

    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Test Member",
        balance=0,
    )
    db_session.add(member)

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Test Cash Out",
        category="equipment",
        total_amount=10000,
        status="open",
    )
    db_session.add(cash_out)
    await db_session.flush()

    # Test: List notes
    service = NotesService(db_session)
    notes, total = await service.list_notes(cash_out_id=cash_out.id)

    # Verify
    assert len(notes) == 0


@pytest.mark.asyncio
async def test_delete_note_as_author(db_session: AsyncSession):
    """Delete a note as the author."""
    # Setup
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)

    author = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Author",
        balance=0,
    )
    db_session.add(author)

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=author.id,
        paid_by=author.id,
        title="Test Cash Out",
        category="equipment",
        total_amount=10000,
        status="open",
    )
    db_session.add(cash_out)
    await db_session.flush()

    # Create note
    service = NotesService(db_session)
    note = await service.add_note(
        cash_out_id=cash_out.id,
        author_member_id=author.id,
        content="Note to delete",
    )

    # Test: Delete as author
    result = await service.delete_note(
        note_id=note.id,
        requester_member_id=author.id,
        is_admin=False,
        cash_out_id=cash_out.id,
    )

    # Verify
    assert result is True

    # Check note is deleted
    notes, total = await service.list_notes(cash_out_id=cash_out.id)
    assert len(notes) == 0


@pytest.mark.asyncio
async def test_delete_note_as_admin(db_session: AsyncSession):
    """Delete a note as an admin (not the author)."""
    # Setup
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)

    author = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Author",
        balance=0,
    )
    db_session.add(author)

    admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Admin",
        balance=0,
    )
    db_session.add(admin)

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=author.id,
        paid_by=author.id,
        title="Test Cash Out",
        category="equipment",
        total_amount=10000,
        status="open",
    )
    db_session.add(cash_out)
    await db_session.flush()

    # Create note by author
    service = NotesService(db_session)
    note = await service.add_note(
        cash_out_id=cash_out.id,
        author_member_id=author.id,
        content="Author's note",
    )

    # Test: Delete as admin
    result = await service.delete_note(
        note_id=note.id,
        requester_member_id=admin.id,
        is_admin=True,
        cash_out_id=cash_out.id,
    )

    # Verify
    assert result is True

    # Check note is deleted
    notes, total = await service.list_notes(cash_out_id=cash_out.id)
    assert len(notes) == 0


@pytest.mark.asyncio
async def test_delete_note_not_author_raises(db_session: AsyncSession):
    """Non-author, non-admin cannot delete a note."""
    # Setup
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)

    author = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Author",
        balance=0,
    )
    db_session.add(author)

    other_member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        name="Other Member",
        balance=0,
    )
    db_session.add(other_member)

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=author.id,
        paid_by=author.id,
        title="Test Cash Out",
        category="equipment",
        total_amount=10000,
        status="open",
    )
    db_session.add(cash_out)
    await db_session.flush()

    # Create note by author
    service = NotesService(db_session)
    note = await service.add_note(
        cash_out_id=cash_out.id,
        author_member_id=author.id,
        content="Author's note",
    )

    # Test: Try to delete as non-author, non-admin
    with pytest.raises(PermissionError, match="Only the note author or admin can delete"):
        await service.delete_note(
            note_id=note.id,
            requester_member_id=other_member.id,
            is_admin=False,
            cash_out_id=cash_out.id,
        )

    # Verify note still exists
    notes, total = await service.list_notes(cash_out_id=cash_out.id)
    assert len(notes) == 1


@pytest.mark.asyncio
async def test_delete_note_not_found(db_session: AsyncSession):
    """Deleting a non-existent note raises ValueError."""
    service = NotesService(db_session)

    with pytest.raises(ValueError, match="Note not found"):
        await service.delete_note(
            note_id=uuid.uuid4(),
            requester_member_id=uuid.uuid4(),
            is_admin=False,
            cash_out_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_attachment_must_be_http(db_session: AsyncSession):
    """A note attachment is rendered as a link; only http(s) may pass.

    `javascript:` and `data:` URLs turn an attachment into a phishing page
    inside the member's sheet.
    """
    tenant = Tenant(id=uuid.uuid4(), name="Attach", invite_code="att1")
    db_session.add(tenant)
    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Author", balance=0
    )
    db_session.add(member)
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=member.id,
        paid_by=member.id,
        title="Court",
        category="booking",
        total_amount=10_000,
        status="closed",
    )
    db_session.add(cash_out)
    await db_session.flush()
    service = NotesService(db_session)

    for bad in (
        "javascript:alert(document.cookie)",
        "data:text/html,<script>alert(1)</script>",
        "file:///etc/passwd",
    ):
        with pytest.raises(ValueError, match="http"):
            await service.add_note(
                cash_out_id=cash_out.id,
                author_member_id=member.id,
                content="look",
                attachment_url=bad,
            )

    note = await service.add_note(
        cash_out_id=cash_out.id,
        author_member_id=member.id,
        content="look",
        attachment_url="https://example.com/receipt.pdf",
    )
    assert note.attachment_url == "https://example.com/receipt.pdf"
