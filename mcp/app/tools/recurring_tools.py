"""MCP tools for recurring expense management."""

import json
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.member_repo import MemberRepo
from app.repositories.recurring_repo import RecurringRepo
from app.repositories.cash_out_repo import CashOutRepo
from app.tools._response import ok, fail


async def _resolve_member(repo: MemberRepo, tenant_uuid: uuid.UUID, identifier: str):
    member = await repo.get_by_name(tenant_uuid, identifier)
    if member is not None:
        return member
    try:
        member_uuid = uuid.UUID(identifier)
        member = await repo.get_by_id(member_uuid)
        if member and member.tenant_id == tenant_uuid:
            return member
        return None
    except ValueError:
        return None


async def list_recurring(
    db: AsyncSession,
    tenant_id: str,
    is_active: bool | None = None,
    category: str | None = None,
    title_search: str | None = None,
) -> dict:
    """List recurring expense templates."""
    repo = RecurringRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    recurring_list = await repo.list_by_tenant(
        tenant_uuid, is_active=is_active, category=category, title_search=title_search,
    )

    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    items = [
        {
            "id": str(r.id),
            "title": r.title,
            "category": r.category,
            "total_amount": r.total_amount,
            "paid_by_name": member_names.get(r.paid_by, "Unknown"),
            "cron_pattern": r.cron_pattern,
            "is_active": r.is_active,
        }
        for r in recurring_list
    ]

    return ok(
        f"{len(items)} recurring expense(s) found",
        {"recurring": items},
    )


async def create_recurring(
    db: AsyncSession,
    tenant_id: str,
    created_by_name: str,
    paid_by_name: str,
    title: str,
    category: str,
    total_amount: int,
    cron_pattern: str,
    line_items: list[dict] | None = None,
    split_type: str = "equal",
    participant_names: list[str] | None = None,
    discount_amount: int = 0,
    requester_member_id: str | None = None,
) -> dict:
    """Create a recurring expense template."""
    repo = RecurringRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    created_by = await _resolve_member(member_repo, tenant_uuid, created_by_name)
    paid_by = await _resolve_member(member_repo, tenant_uuid, paid_by_name)

    if not created_by:
        raise ValueError(f"Creator '{created_by_name}' not found.")
    if not paid_by:
        raise ValueError(f"Payer '{paid_by_name}' not found.")

    # Security check: only the template creator (created_by) or an admin/owner can create a template
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if created_by.id != requester_uuid:
            requester_member = await member_repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can create recurring templates.")

    if discount_amount < 0:
        raise ValueError("Recurring discount_amount cannot be negative")
    if discount_amount > total_amount:
        raise ValueError("Recurring discount_amount cannot exceed total_amount")

    template_items = line_items or [
        {
            "description": title,
            "quantity": 1,
            "unit_price": total_amount + discount_amount,
            "split_type": split_type,
            "participant_names": participant_names or [],
        }
    ]

    recurring = await repo.create_template(
        tenant_id=tenant_uuid,
        created_by=created_by.id,
        paid_by=paid_by.id,
        title=title,
        category=category,
        total_amount=total_amount,
        discount_amount=discount_amount,
        line_items=template_items,
        cron_pattern=cron_pattern,
    )

    await db.commit()

    return ok(
        f"Recurring expense '{title}' created: {total_amount:,} VND, {cron_pattern}",
        {
            "id": str(recurring.id),
            "title": title,
            "category": category,
            "total_amount": total_amount,
            "discount_amount": discount_amount,
            "paid_by_name": paid_by.name,
            "cron_pattern": cron_pattern,
            "is_active": True,
        },
    )


async def update_recurring(
    db: AsyncSession,
    tenant_id: str,
    recurring_id: str,
    title: str | None = None,
    category: str | None = None,
    total_amount: int | None = None,
    cron_pattern: str | None = None,
    requester_member_id: str | None = None,
) -> dict:
    """Update a recurring expense template."""
    repo = RecurringRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    recurring_uuid = uuid.UUID(recurring_id)

    recurring = await repo.get_by_id_tenant(recurring_uuid, tenant_uuid)
    if not recurring:
        raise ValueError("Recurring template not found or access denied.")

    # Security check: only the creator or an admin/owner can update a template
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if recurring.created_by != requester_uuid:
            member_repo = MemberRepo(db)
            requester_member = await member_repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can update this recurring template.")

    updates = {}
    if title is not None:
        updates["title"] = title
    if category is not None:
        updates["category"] = category
    if total_amount is not None:
        updates["total_amount"] = total_amount
    if cron_pattern is not None:
        updates["cron_pattern"] = cron_pattern

    if not updates:
        return fail("No changes specified.")

    recurring = await repo.update_template(recurring_uuid, tenant_uuid, **updates)
    await db.commit()

    return ok(
        f"Recurring expense '{recurring.title}' updated.",
        {
            "id": str(recurring.id),
            "title": recurring.title,
            "category": recurring.category,
            "total_amount": recurring.total_amount,
            "cron_pattern": recurring.cron_pattern,
        },
    )


async def toggle_recurring(
    db: AsyncSession,
    tenant_id: str,
    recurring_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Toggle a recurring expense between active and paused."""
    repo = RecurringRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    recurring_uuid = uuid.UUID(recurring_id)

    recurring = await repo.get_by_id_tenant(recurring_uuid, tenant_uuid)
    if not recurring:
        raise ValueError("Recurring template not found or access denied.")

    # Security check: only the creator or an admin/owner can toggle a template
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if recurring.created_by != requester_uuid:
            member_repo = MemberRepo(db)
            requester_member = await member_repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can toggle this recurring template.")

    recurring = await repo.toggle_active(recurring_uuid, tenant_uuid)
    await db.commit()

    return ok(
        f"Recurring expense '{recurring.title}' is now {'ACTIVE' if recurring.is_active else 'PAUSED'}.",
        {"id": str(recurring.id), "title": recurring.title, "is_active": recurring.is_active},
    )


async def delete_recurring(
    db: AsyncSession,
    tenant_id: str,
    recurring_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Delete a recurring expense template."""
    repo = RecurringRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    recurring_uuid = uuid.UUID(recurring_id)

    recurring = await repo.get_by_id_tenant(recurring_uuid, tenant_uuid)
    if not recurring:
        raise ValueError("Recurring template not found or access denied.")

    # Security check: only the creator or an admin/owner can delete a template
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if recurring.created_by != requester_uuid:
            member_repo = MemberRepo(db)
            requester_member = await member_repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can delete this recurring template.")

    title = recurring.title
    await repo.delete_template(recurring_uuid, tenant_uuid)
    await db.commit()

    return ok(
        f"Recurring expense '{title}' deleted.",
        {"id": recurring_id, "title": title, "deleted": True},
    )


async def execute_recurring(
    db: AsyncSession,
    tenant_id: str,
    recurring_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Execute a recurring template to create a new expense (cash out)."""
    from app.tools.expense_tools import _apply_discount_to_share_maps, calculate_shares

    repo = RecurringRepo(db)
    member_repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    recurring_uuid = uuid.UUID(recurring_id)

    recurring = await repo.get_by_id_tenant(recurring_uuid, tenant_uuid)
    if not recurring:
        raise ValueError("Recurring template not found or access denied.")

    # Security check: only the creator or an admin/owner can execute a template
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if recurring.created_by != requester_uuid:
            requester_member = await member_repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can execute this recurring template.")

    if not recurring.is_active:
        raise ValueError("Cannot execute a paused recurring template. Resume it first.")

    stored_items = json.loads(recurring.line_items)

    paid_by = await member_repo.get_by_id(recurring.paid_by)
    if not paid_by or paid_by.tenant_id != tenant_uuid:
        raise ValueError("Payer no longer exists in the group or access denied.")

    prepared_items = []
    for item_data in stored_items:
        qty = item_data.get("quantity", 1)
        price = item_data.get("unit_price", recurring.total_amount)
        line_discount_amount = int(item_data.get("discount_amount", 0) or 0)
        subtotal = qty * price
        if line_discount_amount < 0:
            raise ValueError("Line item discount_amount cannot be negative")
        if line_discount_amount > subtotal:
            raise ValueError("Line item discount_amount cannot exceed subtotal")
        amount = subtotal - line_discount_amount

        participant_names = item_data.get("participant_names", [])
        participants = []
        for pname in participant_names:
            m = await _resolve_member(member_repo, tenant_uuid, pname)
            if m:
                participants.append(m)

        if not participants:
            all_members = await member_repo.get_by_tenant(tenant_uuid)
            participants = [m for m in all_members if m.id != recurring.paid_by]

        participant_ids = [str(p.id) for p in participants]
        split_type = item_data.get("split_type", "equal")
        split_values = item_data.get("custom_amounts") or item_data.get("percentages")

        try:
            shares = calculate_shares(subtotal, participant_ids, split_type, split_values)
        except ValueError:
            shares = {pid: subtotal // len(participant_ids) for pid in participant_ids}
            for pid in participant_ids[: subtotal % len(participant_ids)]:
                shares[pid] += 1

        shares = _apply_discount_to_share_maps([shares], line_discount_amount)[0]

        prepared_items.append({
            "description": item_data.get("description", recurring.title),
            "quantity": qty,
            "unit_price": price,
            "discount_amount": line_discount_amount,
            "amount": amount,
            "sort_order": len(prepared_items),
            "participant_shares": {uuid.UUID(pid): share for pid, share in shares.items()},
        })

    if recurring.discount_amount > 0 and prepared_items:
        adjusted_share_maps = _apply_discount_to_share_maps(
            [
                {str(member_id): share for member_id, share in item["participant_shares"].items()}
                for item in prepared_items
            ],
            recurring.discount_amount,
        )
        for prepared_item, share_map in zip(prepared_items, adjusted_share_maps, strict=False):
            prepared_item["participant_shares"] = {
                uuid.UUID(member_id): share for member_id, share in share_map.items()
            }

    if not prepared_items:
        prepared_items = [{
            "description": recurring.title,
            "quantity": 1,
            "unit_price": recurring.total_amount + recurring.discount_amount,
            "discount_amount": 0,
            "amount": recurring.total_amount,
            "sort_order": 0,
            "participant_shares": {},
        }]

    cash_out = await cash_out_repo.create_with_line_items(
        tenant_id=tenant_uuid,
        created_by=recurring.created_by,
        paid_by=recurring.paid_by,
        title=f"{recurring.title}",
        category=recurring.category,
        line_items_data=prepared_items,
        notes=f"Auto-generated from recurring template {recurring.id}",
        discount_amount=recurring.discount_amount,
    )

    await db.commit()

    return ok(
        f"Expense created from recurring: {cash_out.title} ({cash_out.total_amount:,} VND)",
        {
            "cash_out_id": str(cash_out.id),
            "title": cash_out.title,
            "category": recurring.category,
            "total_amount": cash_out.total_amount,
            "paid_by_name": paid_by.name,
            "status": "open",
            "source_recurring_id": recurring_id,
        },
    )
