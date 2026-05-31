"""MCP tools for expense/cash out management."""
import re
import uuid
from collections import defaultdict
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.member_repo import MemberRepo
from app.repositories.cash_out_repo import CashOutRepo
from app.tools._response import ok, fail


async def _resolve_member(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    member_identifier: str,
):
    member = await repo.get_by_name(tenant_uuid, member_identifier)
    if member is not None:
        return member

    try:
        member_uuid = uuid.UUID(member_identifier)
        member = await repo.get_by_id(member_uuid)
        if member and member.tenant_id == tenant_uuid:
            return member
        return None
    except ValueError:
        return None


async def _resolve_participants(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    member_identifiers: list[str],
):
    participants = []
    participant_ids: list[str] = []

    for member_identifier in member_identifiers:
        member = await _resolve_member(repo, tenant_uuid, member_identifier)
        if member is None:
            raise ValueError(f"Participant '{member_identifier}' not found.")
        participants.append(member)
        participant_ids.append(str(member.id))

    return participants, participant_ids


def _normalize_split_mapping(
    participants_by_name: dict[str, uuid.UUID],
    custom_splits: dict[str, int] | None,
) -> dict[str, int] | None:
    if not custom_splits:
        return None

    normalized: dict[str, int] = {}
    for key, value in custom_splits.items():
        member_uuid = participants_by_name.get(key)
        if member_uuid is not None:
            normalized[str(member_uuid)] = value
            continue

        try:
            normalized[str(uuid.UUID(key))] = value
        except ValueError:
            raise ValueError(f"Unknown member in split config: {key}")

    return normalized


def _participant_name_map(participants) -> dict[str, uuid.UUID]:
    return {participant.name: participant.id for participant in participants}


def _aggregate_shares(line_item_shares: list[dict[str, int]]) -> dict[uuid.UUID, int]:
    totals: defaultdict[uuid.UUID, int] = defaultdict(int)
    for shares in line_item_shares:
        for member_id, share_amount in shares.items():
            totals[uuid.UUID(member_id)] += share_amount
    return dict(totals)


def _apply_discount_to_share_maps(
    line_item_shares: list[dict[str, int]],
    discount_amount: int,
) -> list[dict[str, int]]:
    if discount_amount <= 0:
        return line_item_shares

    member_totals: dict[str, int] = {}
    for shares in line_item_shares:
        for member_id, share_amount in shares.items():
            member_totals[member_id] = member_totals.get(member_id, 0) + share_amount

    gross_total = sum(member_totals.values())
    if gross_total <= 0:
        return line_item_shares

    member_discounts: dict[str, int] = {}
    assigned_discount = 0
    ordered_member_ids = sorted(member_totals)
    for member_id in ordered_member_ids:
        member_discount = member_totals[member_id] * discount_amount // gross_total
        member_discounts[member_id] = member_discount
        assigned_discount += member_discount

    remainder = discount_amount - assigned_discount
    for member_id in ordered_member_ids:
        if remainder <= 0:
            break
        member_discounts[member_id] += 1
        remainder -= 1

    adjusted_shares = [
        {member_id: share_amount for member_id, share_amount in shares.items()}
        for shares in line_item_shares
    ]
    remaining_member_discounts = dict(member_discounts)
    for shares in adjusted_shares:
        for member_id in sorted(shares):
            reduction = min(shares[member_id], remaining_member_discounts.get(member_id, 0))
            shares[member_id] -= reduction
            remaining_member_discounts[member_id] = (
                remaining_member_discounts.get(member_id, 0) - reduction
            )

    return adjusted_shares


def _format_share_lines(participants, shares_by_id: dict[str, int], prefix: str = "") -> list[str]:
    return [f"{prefix}{participant.name}: {shares_by_id[str(participant.id)]:,} VND" for participant in participants]


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _has_weak_payable_marker_with_amount(context: str) -> bool:
    patterns = (
        r"(?:thanh\s*toán|total)\s*[:=-]?\s*\d[\d\s,\.]*\s*(?:k|vnd|đ)?",
        r"\d[\d\s,\.]*\s*(?:k|vnd|đ)\s*(?:thanh\s*toán|total)",
    )
    return any(re.search(pattern, context) for pattern in patterns)


def _looks_like_discounted_receipt_context(
    *,
    title: str | None,
    notes: str | None,
    line_items: list[dict] | None,
) -> bool:
    context_parts = [title or "", notes or ""]
    if line_items:
        context_parts.extend(str(item.get("description", "")) for item in line_items)
    context = " ".join(context_parts).lower()

    has_discount_style_adjustment = any(
        marker in context
        for marker in (
            "discount",
            "giảm giá",
            "khuyến mãi",
            "voucher",
            "coupon",
            "subtotal",
            "tạm tính",
            "rounding",
            "làm tròn",
        )
    )
    has_fee_adjustment = any(
        marker in context
        for marker in (
            "vat",
            "tax",
            "service fee",
            "phí dịch vụ",
        )
    )
    has_strong_final_payable_marker = any(
        marker in context
        for marker in (
            "phải trả",
            "final payable",
            "grand total",
        )
    )
    has_weak_final_payable_marker_with_amount = _has_weak_payable_marker_with_amount(context)

    return (
        has_discount_style_adjustment
        and (has_strong_final_payable_marker or has_weak_final_payable_marker_with_amount)
    ) or (
        has_fee_adjustment
        and (
            has_strong_final_payable_marker
            or has_weak_final_payable_marker_with_amount
        )
    )


async def _load_member_name_map(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
) -> dict[str, uuid.UUID]:
    members = await repo.get_by_tenant(tenant_uuid)
    return {member.name: member.id for member in members}


def _validate_split_config(
    *,
    split_type: str,
    participant_names: list[str],
    split_values: dict[str, int] | None,
    total_amount: int,
) -> list[str]:
    errors: list[str] = []

    if split_type == "equal":
        return errors

    if not split_values:
        errors.append(f"{split_type.capitalize()} split requires custom_splits values.")
        return errors

    participant_set = set(participant_names)
    value_keys = set(split_values.keys())
    if participant_set != value_keys:
        errors.append(
            f"{split_type.capitalize()} split keys must exactly match participant names."
        )

    if split_type == "custom":
        total_split = sum(split_values.get(name, 0) for name in participant_names)
        if total_split != total_amount:
            errors.append(
                f"Custom split must sum to {total_amount:,} VND; got {total_split:,} VND."
            )
        return errors

    if split_type == "percentage":
        total_pct = sum(split_values.get(name, 0) for name in participant_names)
        if total_pct != 100:
            errors.append(f"Percentage split must sum to 100; got {total_pct}.")
        return errors

    errors.append(f"Unknown split_type: {split_type}")
    return errors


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

    def track_missing(names: list[str]) -> None:
        for name in names:
            if name not in member_name_map and name not in missing_members:
                missing_members.append(name)

    track_missing([created_by_name, paid_by_name])

    normalized_participants = _dedupe_preserve_order(participant_names or [])
    normalized_line_items: list[dict] = []

    if line_items:
        if len(line_items) == 0:
            errors.append("At least one line item is required.")

        line_item_total = 0
        for item in line_items:
            description = item.get("description")
            quantity = int(item.get("quantity", 1) or 0)
            unit_price = int(item.get("unit_price", 0) or 0)
            if not description or unit_price <= 0:
                errors.append("Each line item must include description and positive unit_price.")
                continue
            if quantity <= 0:
                errors.append(f"Line item '{description}' must have quantity greater than zero.")
                continue

            item_participants = _dedupe_preserve_order(
                list(item.get("participant_names") or item.get("participant_ids") or normalized_participants)
            )
            if not item_participants:
                errors.append(f"Line item '{description}' must have at least one participant.")

            line_split_type = item.get("split_type", split_type)
            line_split_values = item.get("custom_splits", custom_splits)
            discount_amount = int(item.get("discount_amount", 0) or 0)
            line_subtotal = quantity * unit_price
            if discount_amount < 0:
                errors.append(f"Line item '{description}' discount_amount cannot be negative.")
                continue
            if discount_amount > line_subtotal:
                errors.append(
                    f"Line item '{description}' discount_amount cannot exceed subtotal."
                )
                continue
            line_amount = line_subtotal - discount_amount
            line_item_total += line_amount

            track_missing(item_participants)
            if line_split_values:
                track_missing(list(line_split_values.keys()))

            errors.extend(
                _validate_split_config(
                    split_type=line_split_type,
                    participant_names=item_participants,
                    split_values=line_split_values,
                    total_amount=line_subtotal,
                )
            )

            normalized_line_items.append(
                {
                    "description": description,
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "discount_amount": discount_amount,
                    "amount": line_amount,
                    "participant_names": item_participants,
                    "split_type": line_split_type,
                    "custom_splits": line_split_values,
                }
            )

        computed_total = line_item_total
        provided_total_amount = int(total_amount or 0)
        if (
            provided_total_amount > 0
            and provided_total_amount != line_item_total
            and _looks_like_discounted_receipt_context(
                title=title,
                notes=notes,
                line_items=line_items,
            )
        ):
            computed_total = provided_total_amount
            warnings.append(
                "Used final payable total_amount instead of raw line-item subtotal because receipt context indicates discount or total adjustment."
            )
    else:
        computed_total = int(total_amount or 0)
        if not title:
            errors.append("Simple cash out requires a title.")
        if computed_total <= 0:
            errors.append("Simple cash out requires a positive total_amount.")
        if not normalized_participants:
            errors.append("Simple cash out requires participant_names.")

        track_missing(normalized_participants)
        if custom_splits:
            track_missing(list(custom_splits.keys()))

        errors.extend(
            _validate_split_config(
                split_type=split_type,
                participant_names=normalized_participants,
                split_values=custom_splits,
                total_amount=computed_total,
            )
        )

        if normalized_participants and paid_by_name not in normalized_participants:
            errors.append(f"Payer '{paid_by_name}' must be a participant.")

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


def calculate_shares(
    total_amount: int,
    participant_ids: list[str],
    split_type: str,
    custom_splits: dict[str, int] | None = None,
) -> dict[str, int]:
    """Calculate share amounts based on split type.

    Args:
        total_amount: Total expense amount
        participant_ids: List of participant member IDs (as strings)
        split_type: One of 'equal', 'custom', 'percentage'
        custom_splits: For 'custom': dict of name -> amount
                       For 'percentage': dict of name -> percentage

    Returns:
        Dict mapping participant ID to their share amount
    """
    if split_type == "equal":
        share = total_amount // len(participant_ids)
        remainder = total_amount % len(participant_ids)

        result = {}
        for i, pid in enumerate(participant_ids):
            amount = share
            if i < remainder:
                amount += 1
            result[pid] = amount
        return result

    elif split_type == "custom":
        if not custom_splits:
            raise ValueError("Custom split requires custom_splits dict")
        # Convert name-based splits to ID-based
        return {pid: custom_splits.get(pid, 0) for pid in participant_ids}

    elif split_type == "percentage":
        if not custom_splits:
            raise ValueError("Percentage split requires custom_splits dict")

        # Validate percentages sum to 100
        total_pct = sum(custom_splits.get(pid, 0) for pid in participant_ids)
        if total_pct != 100:
            raise ValueError(f"Percentages must sum to 100: got {total_pct}")

        # Calculate shares
        result = {}
        for pid in participant_ids:
            pct = custom_splits.get(pid, 0)
            share = round(total_amount * pct / 100)
            result[pid] = share

        # Adjust for rounding errors
        calculated_total = sum(result.values())
        if calculated_total != total_amount and participant_ids:
            diff = total_amount - calculated_total
            result[participant_ids[0]] += diff

        return result

    else:
        raise ValueError(f"Unknown split_type: {split_type}")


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
    created_by = await _resolve_member(repo, tenant_uuid, created_by_id)
    paid_by = await _resolve_member(repo, tenant_uuid, paid_by_id)

    if not created_by:
        raise ValueError(f"Creator '{created_by_id}' not found.")
    if not paid_by:
        raise ValueError(f"Payer '{paid_by_id}' not found.")

    # Security check: only the creator (created_by) or an admin/owner can create an expense
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if created_by.id != requester_uuid:
            requester_member = await repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can create expenses.")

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
                'description': title,
                'quantity': 1,
                'unit_price': total_amount,
                'participant_shares': {
                    uuid.UUID(pid): amount for pid, amount in shares_by_id.items()
                },
            }
        ],
        notes=notes,
    )

    await db.commit()

    # Build shares list with member name resolution
    participant_lookup = {str(p.id): p for p in participants}
    shares_list = [
        {
            "member_id": pid,
            "name": participant_lookup[pid].name,
            "amount": amount,
        }
        for pid, amount in shares_by_id.items()
    ]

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
    if not line_items:
        raise ValueError("At least one line item is required.")

    for item in line_items:
        if 'description' not in item or 'unit_price' not in item:
            raise ValueError("Each line item must have 'description' and 'unit_price'.")
        item.setdefault('quantity', 1)

    # Get members by ID
    created_by = await _resolve_member(repo, tenant_uuid, created_by_id)
    paid_by = await _resolve_member(repo, tenant_uuid, paid_by_id)

    if not created_by:
        raise ValueError(f"Creator '{created_by_id}' not found.")
    if not paid_by:
        raise ValueError(f"Payer '{paid_by_id}' not found.")

    # Security check: only the creator (created_by) or an admin/owner can create an expense
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if created_by.id != requester_uuid:
            requester_member = await repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can create expenses.")

    prepared_line_items = []
    line_item_share_maps: list[dict[str, int]] = []
    overall_participants: dict[str, object] = {}

    for index, item in enumerate(line_items):
        participant_identifiers = item.get('participant_names') or item.get('participant_ids') or participant_ids
        if not participant_identifiers:
            raise ValueError(f"Line item '{item['description']}' must have at least one participant.")

        line_participants, resolved_participant_ids = await _resolve_participants(
            repo,
            tenant_uuid,
            list(participant_identifiers),
        )
        for participant in line_participants:
            overall_participants[str(participant.id)] = participant

        line_split_type = item.get('split_type', split_type)
        line_custom_splits = item.get('custom_splits', custom_splits)
        normalized_custom_splits = _normalize_split_mapping(
            _participant_name_map(line_participants),
            line_custom_splits,
        )

        line_discount_amount = int(item.get('discount_amount', 0) or 0)
        line_subtotal = item['quantity'] * item['unit_price']
        if line_discount_amount < 0:
            raise ValueError(
                f"Line item '{item['description']}' discount_amount cannot be negative."
            )
        if line_discount_amount > line_subtotal:
            raise ValueError(
                f"Line item '{item['description']}' discount_amount cannot exceed subtotal."
            )
        line_amount = line_subtotal - line_discount_amount
        try:
            shares_by_id = calculate_shares(
                line_subtotal,
                resolved_participant_ids,
                line_split_type,
                normalized_custom_splits,
            )
        except ValueError as e:
            raise ValueError(f"Split calculation error for '{item['description']}': {e}")

        line_item_share_maps.append(shares_by_id)
        prepared_line_items.append(
            {
                'description': item['description'],
                'quantity': item['quantity'],
                'unit_price': item['unit_price'],
                'discount_amount': line_discount_amount,
                'amount': line_amount,
                'sort_order': index,
                'split_type': line_split_type,
                'participant_shares': {uuid.UUID(pid): amount for pid, amount in shares_by_id.items()},
            }
        )

    total_amount = sum(item['amount'] for item in prepared_line_items)
    line_item_share_maps = [
        _apply_discount_to_share_maps([share_map], prepared_item['discount_amount'])[0]
        for prepared_item, share_map in zip(prepared_line_items, line_item_share_maps, strict=False)
    ]
    for prepared_item, share_map in zip(prepared_line_items, line_item_share_maps, strict=False):
        prepared_item['participant_shares'] = {
            uuid.UUID(pid): amount for pid, amount in share_map.items()
        }
    participant_shares = _aggregate_shares(line_item_share_maps)
    ordered_participants = list(overall_participants.values())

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
    shares_list = [
        {
            "member_id": str(mid),
            "name": overall_participants[str(mid)].name,
            "amount": amount,
        }
        for mid, amount in participant_shares.items()
    ]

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


async def list_expenses(
    db: AsyncSession,
    tenant_id: str,
    status: str | None = None,
    category: str | None = None,
    title_search: str | None = None,
    paid_by_name: str | None = None,
) -> dict[str, Any]:
    """List expenses for a tenant with optional filters."""
    repo = CashOutRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    paid_by_id = None
    if paid_by_name:
        m = await _resolve_member(member_repo, tenant_uuid, paid_by_name)
        if m:
            paid_by_id = m.id

    cash_outs = await repo.list_by_tenant(
        tenant_uuid,
        status=status,
        category=category,
        title_search=title_search,
        paid_by=paid_by_id,
    )

    # Resolve member names for paid_by fields
    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    expenses = [
        {
            "id": str(co.id),
            "title": co.title,
            "category": co.category,
            "total_amount": co.total_amount,
            "status": co.status,
            "paid_by_name": member_names.get(co.paid_by, "Unknown"),
        }
        for co in cash_outs
    ]

    return ok(
        f"Listed {len(expenses)} expenses",
        {"expenses": expenses},
    )


async def close_expense(
    db: AsyncSession,
    cash_out_id: str,
    tenant_id: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Close an expense and update member balances.

    Args:
        db: Database session
        cash_out_id: CashOut UUID as string
        tenant_id: Tenant UUID as string for authorization
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with closed expense data and transfers
    """
    from sqlalchemy import select as sa_select
    from app.models.transfer import Transfer

    repo = CashOutRepo(db)
    member_repo = MemberRepo(db)
    cash_out_uuid = uuid.UUID(cash_out_id)
    tenant_uuid = uuid.UUID(tenant_id)

    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: only the creator, payer, or admin/owner can close an expense
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if cash_out.created_by != requester_uuid and cash_out.paid_by != requester_uuid:
            requester_member = await member_repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator, payer, or admins/owners can close this expense.")

    try:
        cash_out = await repo.close_and_update_balances(cash_out_uuid, tenant_uuid)
        await db.commit()
    except ValueError:
        await db.rollback()
        raise

    # Resolve member names for transfers
    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    # Fetch created transfers
    stmt = sa_select(Transfer).where(Transfer.cash_out_id == cash_out_uuid)
    result = await db.execute(stmt)
    transfers = list(result.scalars().all())

    transfer_list = [
        {
            "id": str(t.id),
            "from_name": member_names.get(t.from_member_id, "Unknown"),
            "to_name": member_names.get(t.to_member_id, "Unknown"),
            "amount": t.amount,
        }
        for t in transfers
    ]

    return ok(
        "Expense closed, balances updated",
        {
            "cash_out_id": str(cash_out.id),
            "status": "closed",
            "transfers": transfer_list,
        },
    )


async def get_expense_detail(db: AsyncSession, tenant_id: str, cash_out_id: str) -> dict[str, Any]:
    """Get detailed information about a specific expense.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string

    Returns:
        Structured response dict with expense detail
    """
    from sqlalchemy import select
    from app.models.cash_out import CashOutLineItem, CashOutLineSplit

    repo = CashOutRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    li_stmt = select(CashOutLineItem).where(
        CashOutLineItem.cash_out_id == cash_out_uuid
    ).order_by(CashOutLineItem.sort_order)
    li_result = await db.execute(li_stmt)
    line_items = list(li_result.scalars().all())

    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    # Get all splits for this cash out
    split_stmt = (
        select(CashOutLineSplit)
        .join(CashOutLineItem, CashOutLineItem.id == CashOutLineSplit.cash_out_line_item_id)
        .where(CashOutLineItem.cash_out_id == cash_out_uuid)
    )
    split_result = await db.execute(split_stmt)
    all_splits = list(split_result.scalars().all())

    # Build line items list
    line_items_data = [
        {
            "description": li.description,
            "quantity": li.quantity,
            "unit_price": li.unit_price,
            "discount_amount": li.discount_amount,
            "amount": li.amount,
        }
        for li in line_items
    ]

    # Aggregate participant shares
    participant_totals: dict[uuid.UUID, int] = defaultdict(int)
    for split in all_splits:
        participant_totals[split.member_id] += split.share_amount

    shares_data = [
        {
            "member_id": str(mid),
            "name": member_names.get(mid, "Unknown"),
            "amount": total,
        }
        for mid, total in participant_totals.items()
    ]

    return ok(
        "Expense detail",
        {
            "id": str(cash_out.id),
            "title": cash_out.title,
            "category": cash_out.category,
            "total_amount": cash_out.total_amount,
            "status": cash_out.status,
            "paid_by_name": member_names.get(cash_out.paid_by, "Unknown"),
            "created_by_name": member_names.get(cash_out.created_by, "Unknown"),
            "notes": cash_out.notes,
            "line_items": line_items_data,
            "shares": shares_data,
        },
    )


async def update_expense(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    title: str | None = None,
    category: str | None = None,
    notes: str | None = None,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Update details of an open expense.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        title: New title (optional)
        category: New category (optional)
        notes: New notes (optional)
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with updated expense data
    """
    repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: only the creator or admin/owner can update an expense
    if requester_member_id:
        member_repo = MemberRepo(db)
        requester_uuid = uuid.UUID(requester_member_id)
        if cash_out.created_by != requester_uuid:
            requester_member = await member_repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can update this expense.")

    if cash_out.status != "open":
        raise ValueError(f"Cannot update expense with status: {cash_out.status}")

    updates = []
    if title is not None:
        cash_out.title = title
        updates.append("title")
    if category is not None:
        cash_out.category = category
        updates.append("category")
    if notes is not None:
        cash_out.notes = notes
        updates.append("notes")

    if not updates:
        return fail("No changes specified.")

    await db.commit()
    return ok(
        "Expense updated",
        {
            "cash_out_id": str(cash_out.id),
            "title": cash_out.title,
            "category": cash_out.category,
            "notes": cash_out.notes,
        },
    )


async def cancel_expense(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Cancel a closed expense and reverse all settlement transfers.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with cancelled expense data
    """
    from sqlalchemy import select, update as sa_update
    from app.models.transfer import Transfer
    from app.services.balance import recalculate

    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    repo = CashOutRepo(db)
    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: only admin/owner can cancel a closed expense
    if requester_member_id:
        member_repo = MemberRepo(db)
        requester_uuid = uuid.UUID(requester_member_id)
        requester_member = await member_repo.get_by_id(requester_uuid)
        if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
            raise ValueError("Access denied: only admins or owners can cancel expenses.")

    if cash_out.status != "closed":
        raise ValueError(f"Can only cancel closed expenses. Current status: {cash_out.status}")

    # Check if any settlement transfers are completed
    completed_stmt = select(Transfer).where(
        Transfer.cash_out_id == cash_out_uuid,
        Transfer.status == "completed",
    )
    completed_result = await db.execute(completed_stmt)
    completed_transfers = list(completed_result.scalars().all())

    if completed_transfers:
        raise ValueError(
            f"Cannot cancel: {len(completed_transfers)} settlement transfer(s) are already completed. "
            "Reject them first before cancelling."
        )

    # Cancel all pending transfers
    cancel_stmt = (
        sa_update(Transfer)
        .where(
            Transfer.cash_out_id == cash_out_uuid,
            Transfer.status == "pending",
        )
        .values(status="cancelled")
    )
    await db.execute(cancel_stmt)

    cash_out.status = "cancelled"
    await db.flush()

    # Recalculate balances for all affected members
    all_transfers_stmt = select(Transfer).where(Transfer.cash_out_id == cash_out_uuid)
    all_transfers_result = await db.execute(all_transfers_stmt)
    affected_ids = {cash_out.paid_by}
    for t in all_transfers_result.scalars().all():
        if t.from_member_id:
            affected_ids.add(t.from_member_id)
        affected_ids.add(t.to_member_id)

    for mid in affected_ids:
        await recalculate(db, mid)

    await db.commit()
    return ok(
        "Expense cancelled",
        {
            "cash_out_id": str(cash_out.id),
            "status": "cancelled",
        },
    )


async def delete_expense(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Delete an open (unfinalized) expense.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict confirming deletion
    """
    from sqlalchemy import select, delete as sa_delete
    from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit

    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    repo = CashOutRepo(db)
    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: only the creator or admin/owner can delete an open expense
    if requester_member_id:
        member_repo = MemberRepo(db)
        requester_uuid = uuid.UUID(requester_member_id)
        if cash_out.created_by != requester_uuid:
            requester_member = await member_repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can delete this expense.")

    if cash_out.status != "open":
        raise ValueError(f"Can only delete open expenses. Current status: {cash_out.status}")

    # Delete splits -> line items -> cash out (cascade)
    li_stmt = select(CashOutLineItem.id).where(CashOutLineItem.cash_out_id == cash_out_uuid)
    li_result = await db.execute(li_stmt)
    li_ids = [row[0] for row in li_result.all()]

    if li_ids:
        await db.execute(sa_delete(CashOutLineSplit).where(CashOutLineSplit.cash_out_line_item_id.in_(li_ids)))
    await db.execute(sa_delete(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out_uuid))
    await db.execute(sa_delete(CashOut).where(CashOut.id == cash_out_uuid))

    await db.commit()
    return ok(
        "Expense deleted",
        {
            "cash_out_id": cash_out_id,
            "deleted": True,
        },
    )


async def update_expense_payer(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    new_paid_by_name: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Change the member who paid for an open expense.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        new_paid_by_name: Name or ID of the newly assigned payer
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with updated payer info
    """
    repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    # Security check: only the creator or admin/owner can update the payer of an open expense
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        cash_out = await cash_out_repo.get_by_id(cash_out_uuid)
        if not cash_out or cash_out.tenant_id != tenant_uuid:
            raise ValueError("Expense not found or access denied.")
        if cash_out.created_by != requester_uuid:
            requester_member = await repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the creator or admins/owners can update the payer.")

    # Resolve the new payer member
    new_payer = await _resolve_member(repo, tenant_uuid, new_paid_by_name)
    if not new_payer:
        raise ValueError(f"New payer '{new_paid_by_name}' not found.")

    try:
        cash_out = await cash_out_repo.update_payer(cash_out_uuid, new_payer.id, tenant_uuid)
        await db.commit()
    except ValueError:
        await db.rollback()
        raise

    return ok(
        "Payer updated",
        {
            "cash_out_id": str(cash_out.id),
            "new_paid_by_name": new_payer.name,
        },
    )


async def reopen_expense(
    db: AsyncSession,
    tenant_id: str,
    cash_out_id: str,
    requester_member_id: str | None = None,
) -> dict[str, Any]:
    """Reopen a closed or cancelled expense back to open status for editing.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        requester_member_id: Authenticated member UUID as string

    Returns:
        Structured response dict with reopened expense info
    """
    from sqlalchemy import select, update as sa_update
    from app.models.transfer import Transfer
    from app.services.balance import recalculate

    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    repo = CashOutRepo(db)
    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    # Security check: creator, payer, or admin/owner
    if requester_member_id:
        member_repo = MemberRepo(db)
        requester_uuid = uuid.UUID(requester_member_id)
        requester_member = await member_repo.get_by_id(requester_uuid)
        if not requester_member or requester_member.tenant_id != tenant_uuid:
            raise ValueError("Access denied: invalid member context.")

        is_creator = cash_out.created_by == requester_uuid
        is_payer = cash_out.paid_by == requester_uuid
        is_admin = requester_member.role in ("admin", "owner")

        if not (is_creator or is_payer or is_admin):
            raise ValueError("Access denied: only the creator, payer, or admins/owners can reopen expenses.")

    if cash_out.status not in ("closed", "cancelled"):
        raise ValueError(f"Can only reopen closed or cancelled expenses. Current status: {cash_out.status}")

    # Check if any settlement transfers are already completed
    completed_stmt = select(Transfer).where(
        Transfer.cash_out_id == cash_out_uuid,
        Transfer.status == "completed",
    )
    completed_result = await db.execute(completed_stmt)
    completed_transfers = list(completed_result.scalars().all())

    if completed_transfers:
        raise ValueError(
            f"Cannot reopen: {len(completed_transfers)} settlement transfer(s) are already completed. "
            "Reject them first before reopening."
        )

    # Cancel all pending transfers to reverse outstanding debts
    cancel_stmt = (
        sa_update(Transfer)
        .where(
            Transfer.cash_out_id == cash_out_uuid,
            Transfer.status == "pending",
        )
        .values(status="cancelled")
    )
    await db.execute(cancel_stmt)

    cash_out.status = "open"
    await db.flush()

    # Recalculate balances for all affected members
    all_transfers_stmt = select(Transfer).where(Transfer.cash_out_id == cash_out_uuid)
    all_transfers_result = await db.execute(all_transfers_stmt)
    affected_ids = {cash_out.paid_by}
    for t in all_transfers_result.scalars().all():
        if t.from_member_id:
            affected_ids.add(t.from_member_id)
        affected_ids.add(t.to_member_id)

    for mid in affected_ids:
        await recalculate(db, mid)

    await db.commit()
    return ok(
        "Expense reopened for editing",
        {
            "cash_out_id": str(cash_out.id),
            "status": "open",
        },
    )
