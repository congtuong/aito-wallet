"""MCP tools for expense/cash out management."""
import uuid
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.cash_out import CashOut, CashOutParticipant
from app.models.tenant_member import TenantMember
from app.repositories.member_repo import MemberRepo
from app.repositories.cash_out_repo import CashOutRepo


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
    created_by_name: str,
    paid_by_name: str,
    title: str,
    category: str,
    total_amount: int,
    split_type: str,
    participant_names: list[str],
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
) -> str:
    """Create a shared expense with automatic split calculation.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        created_by_name: Name of member creating the expense
        paid_by_name: Name of member who paid
        title: Expense description
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'
        total_amount: Total expense amount in VND
        split_type: One of 'equal', 'custom', 'percentage'
        participant_names: List of participant names
        custom_splits: For 'custom': dict of name -> amount
                       For 'percentage': dict of name -> percentage
        notes: Optional notes

    Returns:
        Confirmation message
    """
    repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # Get members by name
    created_by = await repo.get_by_name(tenant_uuid, created_by_name)
    paid_by = await repo.get_by_name(tenant_uuid, paid_by_name)

    if not created_by:
        return f"Error: Member '{created_by_name}' not found."
    if not paid_by:
        return f"Error: Member '{paid_by_name}' not found."

    # Get all participants
    participants = []
    participant_ids = []
    for name in participant_names:
        member = await repo.get_by_name(tenant_uuid, name)
        if not member:
            return f"Error: Participant '{name}' not found."
        participants.append(member)
        participant_ids.append(str(member.id))

    # Validate paid_by is in participants
    if str(paid_by.id) not in participant_ids:
        return f"Error: Payer '{paid_by_name}' must be a participant."

    # Calculate shares
    # For custom and percentage splits, convert name-based custom_splits to ID-based
    splits_by_id = None
    if custom_splits:
        # Create name->id mapping
        name_to_id = {member.name: str(member.id) for member in participants}
        splits_by_id = {name_to_id.get(name, name): value for name, value in custom_splits.items()}

    try:
        shares_by_id = calculate_shares(
            total_amount, participant_ids, split_type, splits_by_id
        )
    except ValueError as e:
        return f"Error: {e}"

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
    share_lines = [f"{p.name}: {s:,} VND" for p, s in zip(participants, shares_by_id.values())]
    return f"""Expense created: {title}
Category: {category}
Total: {total_amount:,} VND
Paid by: {paid_by_name}
Split type: {split_type}
Shares:
{chr(10).join(share_lines)}
Status: OPEN (close to update balances)"""


async def create_multi_line_expense(
    db: AsyncSession,
    tenant_id: str,
    created_by_name: str,
    paid_by_name: str,
    category: str,
    line_items: list[dict],
    split_type: str,
    participant_names: list[str],
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
    title: str | None = None,
) -> str:
    """Create a multi-line shared expense with automatic split calculation.

    Use this when an expense has multiple items (e.g., court booking + shuttlecocks + drinks).
    Each line item has description, quantity, and unit_price.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        created_by_name: Name of member creating the expense
        paid_by_name: Name of member who paid
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'
        line_items: List of dicts with keys: description, quantity, unit_price
        split_type: One of 'equal', 'custom', 'percentage'
        participant_names: List of participant names
        custom_splits: For 'custom': dict of name -> amount, For 'percentage': dict of name -> percentage
        notes: Optional notes
        title: Optional title (auto-generated from first line item if not provided)

    Returns:
        Confirmation message with line item details
    """
    repo = MemberRepo(db)
    cash_out_repo = CashOutRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # Validate line items
    if not line_items:
        return "Error: At least one line item is required."

    for item in line_items:
        if 'description' not in item or 'unit_price' not in item:
            return "Error: Each line item must have 'description' and 'unit_price'."
        item.setdefault('quantity', 1)

    # Calculate total from line items
    total_amount = sum(item['quantity'] * item['unit_price'] for item in line_items)

    # Get members by name
    created_by = await repo.get_by_name(tenant_uuid, created_by_name)
    paid_by = await repo.get_by_name(tenant_uuid, paid_by_name)

    if not created_by:
        return f"Error: Member '{created_by_name}' not found."
    if not paid_by:
        return f"Error: Member '{paid_by_name}' not found."

    # Get all participants
    participants = []
    participant_ids = []
    for name in participant_names:
        member = await repo.get_by_name(tenant_uuid, name)
        if not member:
            return f"Error: Participant '{name}' not found."
        participants.append(member)
        participant_ids.append(str(member.id))

    # Validate paid_by is in participants
    if str(paid_by.id) not in participant_ids:
        return f"Error: Payer '{paid_by_name}' must be a participant."

    # Calculate shares
    splits_by_id = None
    if custom_splits:
        name_to_id = {member.name: str(member.id) for member in participants}
        splits_by_id = {name_to_id.get(name, name): value for name, value in custom_splits.items()}

    try:
        shares_by_id = calculate_shares(total_amount, participant_ids, split_type, splits_by_id)
    except ValueError as e:
        return f"Error: {e}"

    participant_shares = {uuid.UUID(pid): amount for pid, amount in shares_by_id.items()}

    # Create with line items
    cash_out = await cash_out_repo.create_with_line_items(
        tenant_id=tenant_uuid,
        created_by=created_by.id,
        paid_by=paid_by.id,
        title=title,
        category=category,
        line_items_data=line_items,
        split_type=split_type,
        participant_shares=participant_shares,
        notes=notes,
    )

    # Format response with line details
    line_details = []
    for item in line_items:
        line_total = item['quantity'] * item['unit_price']
        line_details.append(f"  - {item['description']}: {item['quantity']} x {item['unit_price']:,} = {line_total:,} VND")

    share_lines = [f"  {p.name}: {s:,} VND" for p, s in zip(participants, shares_by_id.values())]

    return f"""Expense created: {cash_out.title}
Category: {category}
Line items:
{chr(10).join(line_details)}
Total: {total_amount:,} VND
Paid by: {paid_by_name}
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
