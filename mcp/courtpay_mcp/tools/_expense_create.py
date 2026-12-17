"""Creating an expense.

Validating a draft and writing it with its line items and splits.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._authorization import (
    authorize_creator_or_admin,
    is_tenant_admin,
    require_active_member,
)
from courtpay_mcp.tools._expense_members import (
    _apply_line_item_discounts,
    _prepare_multi_line_item,
    _resolve_expense_actors,
    _resolve_participants,
)
from courtpay_mcp.tools._expense_shares import (
    _aggregate_shares,
    _build_shares_list,
    _expense_shares_list,
    calculate_shares,
)
from courtpay_mcp.tools._expense_validation import (
    _dedupe_preserve_order,
    _load_member_name_map,
    _normalize_split_mapping,
    _participant_name_map,
    _track_missing_members,
    _validate_line_items,
    _validate_multi_line_items,
    _validate_simple_cash_out,
    validate_participant_list,
)
from courtpay_mcp.tools._response import ok


def _preview_simple_shares(
    *,
    total_amount: int,
    participant_names: list[str],
    split_type: str,
    custom_splits: dict[str, int] | None,
    member_name_map: dict[str, uuid.UUID],
) -> list[dict]:
    """Compute the same per-member shares the single-line write will create."""
    participants_by_name = {name: member_name_map[name] for name in participant_names}
    participant_ids = [str(participants_by_name[name]) for name in participant_names]
    normalized_custom_splits = _normalize_split_mapping(
        participants_by_name, custom_splits
    )
    shares_by_id = calculate_shares(
        total_amount,
        participant_ids,
        split_type,
        normalized_custom_splits,
    )
    return [
        {"name": name, "amount": shares_by_id[str(participants_by_name[name])]}
        for name in participant_names
    ]


def _preview_line_item_shares(
    normalized_line_items: list[dict],
    member_name_map: dict[str, uuid.UUID],
) -> tuple[list[dict], list[dict]]:
    """Compute per-line and aggregate shares with the write path's helpers.

    Line discounts are spread over the shares exactly as
    ``create_multi_line_expense`` does, so the preview numbers match the rows
    persisted after confirmation.
    """
    prepared_items: list[dict] = []
    share_maps: list[dict[str, int]] = []
    names_by_line: list[dict[str, str]] = []
    names_by_id: dict[str, str] = {}

    for item in normalized_line_items:
        participant_names = item["participant_names"]
        participants_by_name = {
            name: member_name_map[name] for name in participant_names
        }
        participant_ids = [
            str(participants_by_name[name]) for name in participant_names
        ]
        normalized_custom_splits = _normalize_split_mapping(
            participants_by_name, item.get("custom_splits")
        )
        normalized_slots = _normalize_split_mapping(
            participants_by_name, item.get("participant_slots")
        )
        line_subtotal = int(item["amount"]) + int(item["discount_amount"])
        shares_by_id = calculate_shares(
            line_subtotal,
            participant_ids,
            item["split_type"],
            normalized_custom_splits,
            slots=normalized_slots,
        )
        prepared_items.append({"discount_amount": int(item["discount_amount"])})
        share_maps.append(shares_by_id)
        line_names = {
            pid: name for pid, name in zip(participant_ids, participant_names)
        }
        names_by_line.append(line_names)
        names_by_id.update(line_names)

    adjusted_share_maps = _apply_line_item_discounts(prepared_items, share_maps)
    line_item_shares: list[dict] = []
    totals: dict[str, int] = {}
    for item, adjusted, line_names in zip(
        normalized_line_items, adjusted_share_maps, names_by_line
    ):
        line_shares: list[dict] = []
        for pid, amount in adjusted.items():
            name = line_names.get(pid) or names_by_id[pid]
            totals[pid] = totals.get(pid, 0) + amount
            line_shares.append({"name": name, "amount": amount})
        line_item_shares.append(
            {
                "description": item["description"],
                "quantity": float(item["quantity"]),
                "unit_price": item["unit_price"],
                "discount_amount": item["discount_amount"],
                "amount": item["amount"],
                "shares": line_shares,
            }
        )

    aggregate_shares = [
        {"name": names_by_id[pid], "amount": amount}
        for pid, amount in totals.items()
    ]
    return aggregate_shares, line_item_shares


async def validate_cash_out(
    db: AsyncSession,
    tenant_id: str,
    *,
    created_by_name: str,
    paid_by_name: str,
    category: str,
    split_type: str,
    participant_names: list[str] | None = None,
    title: str | None = None,
    total_amount: int | None = None,
    line_items: list[dict] | None = None,
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> dict:
    """Validate a cash-out draft without mutating data."""
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    member_name_map = await _load_member_name_map(repo, tenant_uuid)

    errors: list[str] = []
    missing_members: list[str] = []
    warnings: list[str] = []

    _track_missing_members(
        member_name_map, missing_members, [created_by_name, paid_by_name]
    )

    validate_participant_list(list(participant_names or []), errors)
    normalized_participants = _dedupe_preserve_order(participant_names or [])
    normalized_line_items: list[dict] = []

    if line_items:
        normalized_line_items, computed_total = _validate_line_items(
            line_items=line_items,
            split_type=split_type,
            custom_splits=custom_splits,
            total_amount=total_amount,
            title=title,
            notes=notes,
            normalized_participants=normalized_participants,
            member_name_map=member_name_map,
            errors=errors,
            missing_members=missing_members,
            warnings=warnings,
        )
    else:
        computed_total = _validate_simple_cash_out(
            title=title,
            total_amount=total_amount,
            split_type=split_type,
            custom_splits=custom_splits,
            normalized_participants=normalized_participants,
            paid_by_name=paid_by_name,
            member_name_map=member_name_map,
            errors=errors,
            missing_members=missing_members,
        )

    normalized_draft = {
        "created_by_name": created_by_name,
        "paid_by_name": paid_by_name,
        "title": title,
        "category": category,
        "split_type": split_type,
        "participant_names": normalized_participants,
        "custom_splits": custom_splits,
        "line_items": normalized_line_items,
        "total_amount": computed_total,
        "notes": notes,
    }

    line_items_total = sum(int(item["amount"]) for item in normalized_line_items)
    shares_withheld = (
        bool(normalized_line_items)
        and line_items_total != computed_total
        and not errors
        and not missing_members
        and computed_total > 0
    )
    if shares_withheld:
        warnings.append(
            f"Preview shares withheld: line items total {line_items_total} VND does not match "
            f"computed_total {computed_total} VND. Re-validate corrected line items that add up "
            "to the payable total, or validate the net-only draft (total_amount + participants, "
            "without line_items), before asking the user to confirm."
        )

    draft_shares: list[dict] = []
    line_item_shares: list[dict] = []
    if (
        not errors
        and not missing_members
        and computed_total > 0
        and not shares_withheld
    ):
        try:
            if normalized_line_items:
                draft_shares, line_item_shares = _preview_line_item_shares(
                    normalized_line_items, member_name_map
                )
            else:
                draft_shares = _preview_simple_shares(
                    total_amount=computed_total,
                    participant_names=normalized_participants,
                    split_type=split_type,
                    custom_splits=custom_splits,
                    member_name_map=member_name_map,
                )
        except ValueError as exc:
            errors.append(f"Split calculation error: {exc}")

    return {
        "ok": len(errors) == 0 and len(missing_members) == 0,
        "missing_members": missing_members,
        "computed_total": computed_total,
        "errors": errors,
        "warnings": warnings,
        "shares": draft_shares,
        "line_item_shares": line_item_shares,
        "normalized_draft": normalized_draft,
    }


def _line_items_by_member_name(
    line_items: list[dict],
    participant_ids: list[str],
    member_name_by_id: dict[str, str],
) -> list[dict]:
    """Rewrite line items to the name shape ``validate_cash_out`` speaks."""
    named_items: list[dict] = []
    for item in line_items:
        if item.get("participant_names"):
            named_items.append(dict(item))
            continue
        identifiers = item.get("participant_ids") or participant_ids
        named_items.append(
            {
                **{key: value for key, value in item.items() if key != "participant_ids"},
                "participant_names": [
                    member_name_by_id.get(str(identifier), str(identifier))
                    for identifier in identifiers
                ],
            }
        )
    return named_items


async def _assert_draft_valid(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    *,
    created_by_name: str,
    paid_by_name: str,
    category: str,
    split_type: str,
    participant_names: list[str],
    title: str | None,
    total_amount: int | None,
    line_items: list[dict] | None,
    custom_splits: dict[str, int] | None,
    notes: str | None,
) -> dict:
    """Run ``validate_cash_out`` on the draft that is about to be written.

    Every create path calls this before mutating, so an agent that skips the
    dry-run tool still cannot persist a draft the validator rejects (empty
    title, zero total, split that does not add up, unknown member).
    """
    result = await validate_cash_out(
        db,
        str(tenant_uuid),
        created_by_name=created_by_name,
        paid_by_name=paid_by_name,
        category=category,
        split_type=split_type,
        participant_names=participant_names,
        title=title,
        total_amount=total_amount,
        line_items=line_items,
        custom_splits=custom_splits,
        notes=notes,
    )
    if result["ok"]:
        return result
    problems = list(result["errors"])
    problems.extend(f"Unknown member: {name}" for name in result["missing_members"])
    raise ValueError("Expense validation failed: " + "; ".join(problems))


async def create_expense(
    db: AsyncSession,
    tenant_id: str,
    created_by_id: str,
    paid_by_id: str,
    title: str,
    category: str,
    total_amount: int,
    split_type: str,
    participant_ids: list[str],
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
    requester_member_id: str | None = None,
    discount_amount: int = 0,
) -> dict[str, Any]:
    """Create a shared expense with automatic split calculation.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        created_by_id: ID of member creating the expense
        paid_by_id: ID of member who paid
        title: Expense description
        category: Expense category
        total_amount: Amount actually paid in VND (after any discount)
        split_type: One of 'equal', 'custom', 'percentage'
        participant_ids: List of participant member IDs
        custom_splits: For 'custom': dict of member_id -> amount
                       For 'percentage': dict of member_id -> percentage
        notes: Optional notes
        requester_member_id: Authenticated member UUID as string
        discount_amount: Printed discount in VND, recorded on the CashOut row; the
            stored total stays the amount paid and the shares are allocated on it

    Returns:
        Structured response dict with expense data
    """
    repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    discount_amount = int(discount_amount or 0)
    # Only the sign is checked here: the repository compares the discount with
    # the reconstructed gross (paid + discount), so a sale where the printed
    # discount exceeds what was paid (100.000 gross, 60.000 off, 40.000 paid)
    # stays valid.
    if discount_amount < 0:
        raise ValueError("discount_amount cannot be negative.")

    # Get members by ID
    created_by, paid_by = await _resolve_expense_actors(
        repo,
        tenant_uuid,
        created_by_id,
        paid_by_id,
    )

    # Security check: only the creator (created_by) or an admin/owner can create an expense
    await authorize_creator_or_admin(
        repo,
        tenant_uuid,
        requester_member_id,
        created_by.id,
        "Access denied: only the creator or admins/owners can create expenses.",
    )

    # Get all participants
    participants, resolved_participant_ids = await _resolve_participants(
        repo,
        tenant_uuid,
        participant_ids,
    )

    participants_by_name = _participant_name_map(participants)
    normalized_custom_splits = _normalize_split_mapping(
        participants_by_name,
        custom_splits,
    )

    # Validate paid_by is in participants
    if str(paid_by.id) not in resolved_participant_ids:
        raise ValueError(f"Payer '{paid_by.name}' must be a participant.")

    member_name_by_id = {str(member.id): member.name for member in participants}
    await _assert_draft_valid(
        db,
        tenant_uuid,
        created_by_name=created_by.name,
        paid_by_name=paid_by.name,
        category=category,
        split_type=split_type,
        participant_names=[member.name for member in participants],
        title=title,
        total_amount=total_amount,
        line_items=None,
        custom_splits=(
            {
                member_name_by_id.get(key, key): value
                for key, value in normalized_custom_splits.items()
            }
            if normalized_custom_splits
            else None
        ),
        notes=notes,
    )

    try:
        shares_by_id = calculate_shares(
            total_amount,
            resolved_participant_ids,
            split_type,
            normalized_custom_splits,
        )
    except ValueError as e:
        raise ValueError(f"Split calculation error: {e}")

    cash_out = await cash_out_repo.create_with_line_items(
        tenant_id=tenant_uuid,
        created_by=created_by.id,
        paid_by=paid_by.id,
        title=title,
        category=category,
        line_items_data=[
            {
                "description": title,
                "quantity": 1,
                # The line carries the pre-discount amount; the repository
                # subtracts the CashOut discount once, so total_amount is the
                # amount paid and the shares (allocated on that amount) are not
                # discounted twice.
                "unit_price": total_amount + discount_amount,
                "participant_shares": {
                    uuid.UUID(pid): amount for pid, amount in shares_by_id.items()
                },
            }
        ],
        notes=notes,
        discount_amount=discount_amount,
    )

    from courtpay_mcp.services.notifications import finalize_new_cash_out

    cash_out = await finalize_new_cash_out(db, cash_out, cash_out_repo)
    await db.commit()

    shares_list = _expense_shares_list(participants, shares_by_id)

    return ok(
        f"Created expense: {title}",
        {
            "cash_out_id": str(cash_out.id),
            "title": cash_out.title,
            "category": cash_out.category,
            "total_amount": cash_out.total_amount,
            "discount_amount": cash_out.discount_amount,
            "status": cash_out.status,
            "paid_by_name": paid_by.name,
            "shares": shares_list,
        },
    )


async def _authorize_expense_creation(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    created_by,
    requester_member_id: str | None,
) -> None:
    """Allow only the creator or an admin/owner to create an expense."""
    if not requester_member_id:
        return
    denial = "Access denied: only the creator or admins/owners can create expenses."
    requester_member = await require_active_member(
        repo, tenant_uuid, requester_member_id, denial
    )
    if created_by.id == requester_member.id:
        return
    if not is_tenant_admin(requester_member, tenant_uuid):
        raise ValueError(denial)


async def create_multi_line_expense(
    db: AsyncSession,
    tenant_id: str,
    created_by_id: str,
    paid_by_id: str,
    line_items: list[dict],
    split_type: str,
    participant_ids: list[str],
    category: str,
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
    title: str | None = None,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Create a multi-line shared expense with automatic split calculation.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        created_by_id: ID of member creating the expense
        paid_by_id: ID of member who paid
        line_items: List of dicts with keys: description, quantity, unit_price
        split_type: One of 'equal', 'custom', 'percentage'
        participant_ids: List of participant member IDs
        category: Expense category
        custom_splits: For 'custom': dict of member_id -> amount
        notes: Optional notes
        title: Optional title
        requester_member_id: Authenticated member UUID as string
        discount_amount: Printed discount in VND, recorded on the CashOut row; the
            stored total stays the amount paid and the shares are allocated on it

    Returns:
        Structured response dict with expense data
    """
    repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # Validate line items
    _validate_multi_line_items(line_items)

    # Get members by ID
    created_by, paid_by = await _resolve_expense_actors(
        repo,
        tenant_uuid,
        created_by_id,
        paid_by_id,
    )

    # Security check: only the creator (created_by) or an admin/owner can create an expense
    await _authorize_expense_creation(
        repo, tenant_uuid, created_by, requester_member_id
    )

    members = await repo.get_by_tenant(tenant_uuid)
    member_name_by_id = {str(member.id): member.name for member in members}
    await _assert_draft_valid(
        db,
        tenant_uuid,
        created_by_name=created_by.name,
        paid_by_name=paid_by.name,
        category=category,
        split_type=split_type,
        participant_names=[
            member_name_by_id.get(str(participant_id), str(participant_id))
            for participant_id in participant_ids
        ],
        title=title,
        total_amount=None,
        line_items=_line_items_by_member_name(
            line_items, participant_ids, member_name_by_id
        ),
        custom_splits=(
            {
                member_name_by_id.get(key, key): value
                for key, value in custom_splits.items()
            }
            if custom_splits
            else None
        ),
        notes=notes,
    )

    prepared_line_items = []
    line_item_share_maps: list[dict[str, int]] = []
    overall_participants: dict[str, object] = {}

    for index, item in enumerate(line_items):
        prepared_item, shares_by_id = await _prepare_multi_line_item(
            repo,
            tenant_uuid,
            index,
            item,
            participant_ids,
            split_type,
            custom_splits,
            overall_participants,
        )
        line_item_share_maps.append(shares_by_id)
        prepared_line_items.append(prepared_item)

    line_item_share_maps = _apply_line_item_discounts(
        prepared_line_items, line_item_share_maps
    )
    participant_shares = _aggregate_shares(line_item_share_maps)

    # Create with line items
    cash_out = await cash_out_repo.create_with_line_items(
        tenant_id=tenant_uuid,
        created_by=created_by.id,
        paid_by=paid_by.id,
        title=title,
        category=category,
        line_items_data=prepared_line_items,
        notes=notes,
    )

    from courtpay_mcp.services.notifications import finalize_new_cash_out

    cash_out = await finalize_new_cash_out(db, cash_out, cash_out_repo)
    await db.commit()

    # Build shares list with member name resolution
    shares_list = _build_shares_list(overall_participants, participant_shares)

    return ok(
        f"Created expense: {cash_out.title}",
        {
            "cash_out_id": str(cash_out.id),
            "title": cash_out.title,
            "category": cash_out.category,
            "total_amount": cash_out.total_amount,
            "discount_amount": cash_out.discount_amount,
            "status": cash_out.status,
            "paid_by_name": paid_by.name,
            "shares": shares_list,
        },
    )
