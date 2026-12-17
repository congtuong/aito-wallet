"""MCP tools for recurring expense management."""

import json
import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.money import line_subtotal as round_line_subtotal, parse_quantity
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.repositories.recurring_repo import RecurringRepo
from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.tools._authorization import authorize_creator_or_admin
from courtpay_mcp.tools._expense_shares import _validate_participant_slots
from courtpay_mcp.tools._expense_validation import _normalize_split_mapping
from courtpay_mcp.tools._member_resolver import _resolve_member
from courtpay_mcp.tools._response import ok, fail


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
        tenant_uuid,
        is_active=is_active,
        category=category,
        title_search=title_search,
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


def _validate_discount_amount(discount_amount: int, total_amount: int) -> None:
    """A recurring discount must be a non-negative amount within the total."""
    if discount_amount < 0:
        raise ValueError("Recurring discount_amount cannot be negative")
    if discount_amount > total_amount:
        raise ValueError("Recurring discount_amount cannot exceed total_amount")


def _validate_template_slots(template_items: list[dict]) -> None:
    """Reject malformed slot maps stored on a recurring template.

    Participant names are only known for items that declare them; an item
    without a participant list falls back to every member at execution, so
    only the shape of its slot map is checked here.
    """
    for item in template_items:
        slots = item.get("participant_slots")
        if not slots:
            continue
        if not isinstance(slots, dict):
            raise ValueError("participant_slots must map names to integers")
        participant_names = list(item.get("participant_names") or slots.keys())
        _validate_participant_slots(
            slots, participant_names, item.get("split_type", "equal")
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
    await authorize_creator_or_admin(
        member_repo,
        tenant_uuid,
        requester_member_id,
        created_by.id,
        "Access denied: only the creator or admins/owners can create recurring templates.",
    )

    _validate_discount_amount(discount_amount, total_amount)

    template_items = line_items or [
        {
            "description": title,
            "quantity": 1,
            "unit_price": total_amount + discount_amount,
            "split_type": split_type,
            "participant_names": participant_names or [],
        }
    ]

    _validate_template_slots(template_items)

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


def _collect_updates(
    title: str | None,
    category: str | None,
    total_amount: int | None,
    cron_pattern: str | None,
) -> dict:
    """The subset of template fields the caller asked to change."""
    updates = {}
    if title is not None:
        updates["title"] = title
    if category is not None:
        updates["category"] = category
    if total_amount is not None:
        updates["total_amount"] = total_amount
    if cron_pattern is not None:
        updates["cron_pattern"] = cron_pattern
    return updates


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
    await authorize_creator_or_admin(
        MemberRepo(db),
        tenant_uuid,
        requester_member_id,
        recurring.created_by,
        "Access denied: only the creator or admins/owners can update this recurring template.",
    )

    updates = _collect_updates(title, category, total_amount, cron_pattern)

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
    await authorize_creator_or_admin(
        MemberRepo(db),
        tenant_uuid,
        requester_member_id,
        recurring.created_by,
        "Access denied: only the creator or admins/owners can toggle this recurring template.",
    )

    recurring = await repo.toggle_active(recurring_uuid, tenant_uuid)
    await db.commit()

    return ok(
        f"Recurring expense '{recurring.title}' is now {'ACTIVE' if recurring.is_active else 'PAUSED'}.",
        {
            "id": str(recurring.id),
            "title": recurring.title,
            "is_active": recurring.is_active,
        },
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
    await authorize_creator_or_admin(
        MemberRepo(db),
        tenant_uuid,
        requester_member_id,
        recurring.created_by,
        "Access denied: only the creator or admins/owners can delete this recurring template.",
    )

    title = recurring.title
    await repo.delete_template(recurring_uuid, tenant_uuid)
    await db.commit()

    return ok(
        f"Recurring expense '{title}' deleted.",
        {"id": recurring_id, "title": title, "deleted": True},
    )


async def _resolve_recurring_participants(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    recurring,
    participant_names: list,
):
    """Resolve the participants of a recurring line item.

    Falls back to every member of the group except the payer when the line
    item names no participant.
    """
    participants = []
    for pname in participant_names:
        m = await _resolve_member(member_repo, tenant_uuid, pname)
        if m:
            participants.append(m)

    if not participants:
        participants = await _fallback_recurring_participants(
            member_repo, tenant_uuid, recurring
        )

    return participants


async def _fallback_recurring_participants(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    recurring,
) -> list:
    """Fall back to every member of the group except the payer."""
    all_members = await member_repo.get_by_tenant(tenant_uuid)
    return [m for m in all_members if m.id != recurring.paid_by]


def _calculate_recurring_shares(
    subtotal: int,
    participant_ids: list[str],
    split_type: str,
    split_values,
    calculate_shares,
    slots: dict[str, int] | None = None,
) -> dict:
    """Split a recurring line item, falling back to an even split on error.

    A stamped slot map is never silently dropped: when the weighted split
    fails, the error propagates instead of paying an unweighted share.
    """
    try:
        return calculate_shares(
            subtotal, participant_ids, split_type, split_values, slots=slots
        )
    except ValueError:
        if slots:
            raise
        shares = {pid: subtotal // len(participant_ids) for pid in participant_ids}
        for pid in participant_ids[: subtotal % len(participant_ids)]:
            shares[pid] += 1
        return shares


async def _prepare_recurring_item(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    recurring,
    item_data: dict,
    sort_order: int,
    apply_discount_to_share_maps,
    calculate_shares,
) -> dict:
    """Build one prepared line item of an executed recurring template."""
    qty, price, line_discount_amount, subtotal, amount = _recurring_item_amounts(
        item_data, recurring
    )

    participant_names = item_data.get("participant_names", [])
    participants = await _resolve_recurring_participants(
        member_repo, tenant_uuid, recurring, participant_names
    )

    participant_ids = [str(p.id) for p in participants]
    split_type = item_data.get("split_type", "equal")
    split_values = _recurring_split_values(item_data)
    normalized_slots = _normalize_split_mapping(
        {participant.name: participant.id for participant in participants},
        item_data.get("participant_slots"),
    )

    shares = _calculate_recurring_shares(
        subtotal,
        participant_ids,
        split_type,
        split_values,
        calculate_shares,
        slots=normalized_slots,
    )

    shares = apply_discount_to_share_maps([shares], line_discount_amount)[0]

    return {
        "description": item_data.get("description", recurring.title),
        "quantity": float(qty),
        "unit_price": price,
        "discount_amount": line_discount_amount,
        "amount": amount,
        "sort_order": sort_order,
        "participant_shares": {uuid.UUID(pid): share for pid, share in shares.items()},
        "participant_slots": {
            uuid.UUID(pid): count for pid, count in (normalized_slots or {}).items()
        },
    }


def _recurring_item_amounts(
    item_data: dict,
    recurring,
) -> tuple[Decimal, int, int, int, int]:
    """Compute quantity, price, discount, subtotal and amount of a line item."""
    qty = parse_quantity(item_data.get("quantity", 1) or 0)
    price = int(item_data.get("unit_price", recurring.total_amount))
    line_discount_amount = int(item_data.get("discount_amount", 0) or 0)
    subtotal = round_line_subtotal(qty, price)
    if line_discount_amount < 0:
        raise ValueError("Line item discount_amount cannot be negative")
    if line_discount_amount > subtotal:
        raise ValueError("Line item discount_amount cannot exceed subtotal")
    amount = subtotal - line_discount_amount
    return qty, price, line_discount_amount, subtotal, amount


def _recurring_split_values(item_data: dict):
    """Return the custom amounts or percentages declared for a line item."""
    return item_data.get("custom_amounts") or item_data.get("percentages")


def _apply_recurring_discount(
    prepared_items: list[dict],
    discount_amount: int,
    apply_discount_to_share_maps,
) -> None:
    """Spread the template-level discount over the prepared line items."""
    if discount_amount > 0 and prepared_items:
        adjusted_share_maps = apply_discount_to_share_maps(
            _recurring_share_maps(prepared_items),
            discount_amount,
        )
        for prepared_item, share_map in zip(
            prepared_items, adjusted_share_maps, strict=False
        ):
            prepared_item["participant_shares"] = {
                uuid.UUID(member_id): share for member_id, share in share_map.items()
            }


def _recurring_share_maps(prepared_items: list[dict]) -> list[dict[str, int]]:
    """Convert prepared participant shares into string-keyed share maps."""
    return [
        {
            str(member_id): share
            for member_id, share in item["participant_shares"].items()
        }
        for item in prepared_items
    ]


def _default_recurring_item(recurring) -> list[dict]:
    """Build the fallback line item used when the template has no line items."""
    return [
        {
            "description": recurring.title,
            "quantity": 1,
            "unit_price": recurring.total_amount + recurring.discount_amount,
            "discount_amount": 0,
            "amount": recurring.total_amount,
            "sort_order": 0,
            "participant_shares": {},
        }
    ]


async def _load_executable_recurring(
    repo: RecurringRepo,
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    recurring_uuid: uuid.UUID,
    requester_member_id: str | None,
):
    """Load a recurring template and check it may be executed by the requester."""
    recurring = await repo.get_by_id_tenant(recurring_uuid, tenant_uuid)
    if not recurring:
        raise ValueError("Recurring template not found or access denied.")

    # Security check: only the creator or an admin/owner can execute a template
    await authorize_creator_or_admin(
        member_repo,
        tenant_uuid,
        requester_member_id,
        recurring.created_by,
        "Access denied: only the creator or admins/owners can execute this recurring template.",
    )

    if not recurring.is_active:
        raise ValueError("Cannot execute a paused recurring template. Resume it first.")

    return recurring


async def _resolve_recurring_payer(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    recurring,
):
    """Resolve the payer of a recurring template within the tenant."""
    paid_by = await member_repo.get_by_id(recurring.paid_by)
    if not paid_by or paid_by.tenant_id != tenant_uuid:
        raise ValueError("Payer no longer exists in the group or access denied.")
    return paid_by


async def _prepare_recurring_items(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    recurring,
    stored_items: list,
    apply_discount_to_share_maps,
    calculate_shares,
) -> list[dict]:
    """Prepare every stored line item of a recurring template."""
    prepared_items = []
    for item_data in stored_items:
        prepared_items.append(
            await _prepare_recurring_item(
                member_repo,
                tenant_uuid,
                recurring,
                item_data,
                len(prepared_items),
                apply_discount_to_share_maps,
                calculate_shares,
            )
        )
    return prepared_items


def _finalize_recurring_items(
    prepared_items: list[dict],
    recurring,
    apply_discount_to_share_maps,
) -> list[dict]:
    """Apply the template discount and fall back to a default item when empty."""
    _apply_recurring_discount(
        prepared_items, recurring.discount_amount, apply_discount_to_share_maps
    )

    if not prepared_items:
        prepared_items = _default_recurring_item(recurring)

    return prepared_items


async def _create_cash_out_from_recurring(
    cash_out_repo: CashOutRepo,
    tenant_uuid: uuid.UUID,
    recurring,
    prepared_items: list[dict],
):
    """Create the cash out generated by executing a recurring template."""
    return await cash_out_repo.create_with_line_items(
        tenant_id=tenant_uuid,
        created_by=recurring.created_by,
        paid_by=recurring.paid_by,
        title=f"{recurring.title}",
        category=recurring.category,
        line_items_data=prepared_items,
        notes=f"Auto-generated from recurring template {recurring.id}",
        discount_amount=recurring.discount_amount,
    )


async def execute_recurring(
    db: AsyncSession,
    tenant_id: str,
    recurring_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Execute a recurring template to create a new expense (cash out)."""
    from courtpay_mcp.tools.expense_tools import (
        _apply_discount_to_share_maps,
        calculate_shares,
    )

    repo = RecurringRepo(db)
    member_repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    recurring_uuid = uuid.UUID(recurring_id)

    recurring = await _load_executable_recurring(
        repo, member_repo, tenant_uuid, recurring_uuid, requester_member_id
    )

    stored_items = json.loads(recurring.line_items)

    paid_by = await _resolve_recurring_payer(member_repo, tenant_uuid, recurring)

    prepared_items = await _prepare_recurring_items(
        member_repo,
        tenant_uuid,
        recurring,
        stored_items,
        _apply_discount_to_share_maps,
        calculate_shares,
    )

    prepared_items = _finalize_recurring_items(
        prepared_items, recurring, _apply_discount_to_share_maps
    )

    cash_out = await _create_cash_out_from_recurring(
        cash_out_repo, tenant_uuid, recurring, prepared_items
    )

    from courtpay_mcp.services.notifications import finalize_new_cash_out

    cash_out = await finalize_new_cash_out(db, cash_out, cash_out_repo)
    await db.commit()

    return ok(
        f"Expense created from recurring: {cash_out.title} ({cash_out.total_amount:,} VND)",
        {
            "cash_out_id": str(cash_out.id),
            "title": cash_out.title,
            "category": recurring.category,
            "total_amount": cash_out.total_amount,
            "paid_by_name": paid_by.name,
            "status": cash_out.status,
            "source_recurring_id": recurring_id,
        },
    )
