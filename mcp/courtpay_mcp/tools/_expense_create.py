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

    return {
        "ok": len(errors) == 0 and len(missing_members) == 0,
        "missing_members": missing_members,
        "computed_total": computed_total,
        "errors": errors,
        "warnings": warnings,
        "normalized_draft": normalized_draft,
    }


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
) -> dict[str, Any]:
    """Create a shared expense with automatic split calculation.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        created_by_id: ID of member creating the expense
        paid_by_id: ID of member who paid
        title: Expense description
        category: Expense category
        total_amount: Total expense amount in VND
        split_type: One of 'equal', 'custom', 'percentage'
        participant_ids: List of participant member IDs
        custom_splits: For 'custom': dict of member_id -> amount
                       For 'percentage': dict of member_id -> percentage
        notes: Optional notes
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with expense data
    """
    repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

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
                "unit_price": total_amount,
                "participant_shares": {
                    uuid.UUID(pid): amount for pid, amount in shares_by_id.items()
                },
            }
        ],
        notes=notes,
    )

    await db.commit()

    shares_list = _expense_shares_list(participants, shares_by_id)

    return ok(
        f"Created expense: {title}",
        {
            "cash_out_id": str(cash_out.id),
            "title": cash_out.title,
            "category": cash_out.category,
            "total_amount": cash_out.total_amount,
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
    requester_uuid = uuid.UUID(requester_member_id)
    if created_by.id == requester_uuid:
        return
    requester_member = await repo.get_by_id(requester_uuid)
    if not is_tenant_admin(requester_member, tenant_uuid):
        raise ValueError(
            "Access denied: only the creator or admins/owners can create expenses."
        )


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
            "status": cash_out.status,
            "paid_by_name": paid_by.name,
            "shares": shares_list,
        },
    )
