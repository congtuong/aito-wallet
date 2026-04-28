"""MCP tools for expense/cash out management."""
import uuid
from collections import defaultdict
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.member_repo import MemberRepo
from app.repositories.cash_out_repo import CashOutRepo


async def _resolve_member(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    member_identifier: str,
):
    member = await repo.get_by_name(tenant_uuid, member_identifier)
    if member is not None:
        return member

    try:
        return await repo.get_by_id(uuid.UUID(member_identifier))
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


def _format_share_lines(participants, shares_by_id: dict[str, int], prefix: str = "") -> list[str]:
    return [f"{prefix}{participant.name}: {shares_by_id[str(participant.id)]:,} VND" for participant in participants]


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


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

        computed_total = 0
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
            line_amount = quantity * unit_price
            computed_total += line_amount

            track_missing(item_participants)
            if line_split_values:
                track_missing(list(line_split_values.keys()))

            errors.extend(
                _validate_split_config(
                    split_type=line_split_type,
                    participant_names=item_participants,
                    split_values=line_split_values,
                    total_amount=line_amount,
                )
            )

            normalized_line_items.append(
                {
                    "description": description,
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "amount": line_amount,
                    "participant_names": item_participants,
                    "split_type": line_split_type,
                    "custom_splits": line_split_values,
                }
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
) -> str:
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

    Returns:
        Confirmation message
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

    # Format response
    share_lines = _format_share_lines(participants, shares_by_id)
    return f"""Expense created: {title}
Category: {category}
Total: {total_amount:,} VND
Paid by: {paid_by.name}
Split type: {split_type}
Shares:
{chr(10).join(share_lines)}
Status: OPEN (close to update balances)"""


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
) -> str:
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

    Returns:
        Confirmation message with line item details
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

        line_amount = item['quantity'] * item['unit_price']
        try:
            shares_by_id = calculate_shares(
                line_amount,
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
                'amount': line_amount,
                'sort_order': index,
                'split_type': line_split_type,
                'participant_shares': {uuid.UUID(pid): amount for pid, amount in shares_by_id.items()},
            }
        )

    total_amount = sum(item['amount'] for item in prepared_line_items)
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

    # Format response with line details
    line_details = []
    for item in prepared_line_items:
        line_total = item['amount']
        line_details.append(
            f"  - {item['description']}: {item['quantity']} x {item['unit_price']:,} = {line_total:,} VND"
        )

    aggregated_share_strings = {str(member_id): amount for member_id, amount in participant_shares.items()}
    share_lines = _format_share_lines(ordered_participants, aggregated_share_strings, prefix="  ")

    return f"""Expense created: {cash_out.title}
Category: {category}
Line items:
{chr(10).join(line_details)}
Total: {total_amount:,} VND
Paid by: {paid_by.name}
Split type: {split_type}
Shares:
{chr(10).join(share_lines)}
Status: OPEN (close to update balances)"""


async def list_expenses(db: AsyncSession, tenant_id: str) -> str:
    """List all expenses for a tenant.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string

    Returns:
        Formatted string with expense list
    """
    repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_outs = await repo.list_by_tenant(tenant_uuid)

    if not cash_outs:
        return "No expenses found."

    lines = ["Expenses:", ""]
    for co in cash_outs:
        status_emoji = "🟢" if co.status == "open" else "✅" if co.status == "closed" else "❌"
        lines.append(
            f"{status_emoji} {co.title} ({co.category}): {co.total_amount:,} VND - {co.status.upper()}"
        )

    return "\n".join(lines)


async def close_expense(db: AsyncSession, cash_out_id: str, tenant_id: str) -> str:
    """Close an expense and update member balances.

    Args:
        db: Database session
        cash_out_id: CashOut UUID as string
        tenant_id: Tenant UUID as string for authorization

    Returns:
        Confirmation message
    """
    repo = CashOutRepo(db)
    cash_out_uuid = uuid.UUID(cash_out_id)
    tenant_uuid = uuid.UUID(tenant_id)

    try:
        cash_out = await repo.close_and_update_balances(cash_out_uuid, tenant_uuid)
        await db.commit()
        return f"Expense '{cash_out.title}' closed and balances updated."
    except ValueError as e:
        await db.rollback()
        raise ValueError(f"Error: {e}")


async def update_expense_payer(db: AsyncSession, tenant_id: str, cash_out_id: str, new_paid_by_name: str) -> str:
    """Change the member who paid for an open expense.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string
        new_paid_by_name: Name or ID of the newly assigned payer

    Returns:
        Confirmation message
    """
    repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    # Resolve the new payer member
    new_payer = await _resolve_member(repo, tenant_uuid, new_paid_by_name)
    if not new_payer:
        raise ValueError(f"New payer '{new_paid_by_name}' not found.")

    try:
        cash_out = await cash_out_repo.update_payer(cash_out_uuid, new_payer.id, tenant_uuid)
        await db.commit()
        return f"Expense '{cash_out.title}' updated. New payer is '{new_payer.name}'."
    except ValueError as e:
        await db.rollback()
        raise ValueError(f"Error updating payer: {e}")
