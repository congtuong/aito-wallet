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

    # Convert to UUID dict
    participant_shares = {
        uuid.UUID(pid): amount for pid, amount in shares_by_id.items()
    }

    # Create cash out with participants
    cash_out = await cash_out_repo.create_with_participants(
        tenant_id=tenant_uuid,
        created_by=created_by.id,
        paid_by=paid_by.id,
        title=title,
        category=category,
        total_amount=total_amount,
        split_type=split_type,
        participant_shares=participant_shares,
        notes=notes,
    )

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
        participant_shares=participant_shares,
        notes=notes,
    )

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
        return f"Expense '{cash_out.title}' closed and balances updated."
    except ValueError as e:
        return f"Error: {e}"
