"""Resolving the members an expense involves.

Looking up the creator, the payer and the participants, and the per-member
share preparation.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._expense_shares import (
    _apply_discount_to_share_maps,
    calculate_shares,
)
from courtpay_mcp.money import line_subtotal as round_line_subtotal, parse_quantity
from courtpay_mcp.tools._expense_validation import (
    _normalize_split_mapping,
    _participant_name_map,
    _validate_multi_line_item_discount,
    duplicate_participants_message,
)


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


async def _resolve_expense_actors(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    created_by_id: str,
    paid_by_id: str,
):
    """Resolve the creator and payer members of an expense."""
    created_by = await _resolve_member(repo, tenant_uuid, created_by_id)
    paid_by = await _resolve_member(repo, tenant_uuid, paid_by_id)

    if not created_by:
        raise ValueError(f"Creator '{created_by_id}' not found.")
    if not paid_by:
        raise ValueError(f"Payer '{paid_by_id}' not found.")

    return created_by, paid_by


async def _resolve_participants(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    member_identifiers: list[str],
):
    """Resolve the participant list, refusing a member listed twice.

    A repeated identifier would collapse in the share map: the bill keeps
    the total but the second share silently disappears. "Two shares" is a
    custom split, never a repeated name.
    """
    participants = []
    participant_ids: list[str] = []

    for member_identifier in member_identifiers:
        member = await _resolve_member(repo, tenant_uuid, member_identifier)
        if member is None:
            raise ValueError(f"Participant '{member_identifier}' not found.")
        if str(member.id) in participant_ids:
            raise ValueError(duplicate_participants_message([member.name]))
        participants.append(member)
        participant_ids.append(str(member.id))

    return participants, participant_ids


def _calculate_line_item_shares(
    line_subtotal: int,
    resolved_participant_ids: list[str],
    line_split_type: str,
    normalized_custom_splits: dict[str, int] | None,
    description: str,
    slots: dict[str, int] | None = None,
) -> dict[str, int]:
    """Split the subtotal of one line item across its participants."""
    try:
        return calculate_shares(
            line_subtotal,
            resolved_participant_ids,
            line_split_type,
            normalized_custom_splits,
            slots=slots,
        )
    except ValueError as e:
        raise ValueError(f"Split calculation error for '{description}': {e}")


def _line_item_participant_identifiers(
    item: dict,
    participant_ids: list[str],
) -> list[str]:
    """Return the participant identifiers declared for one line item."""
    return (
        item.get("participant_names") or item.get("participant_ids") or participant_ids
    )


async def _prepare_multi_line_item(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    index: int,
    item: dict,
    participant_ids: list[str],
    split_type: str,
    custom_splits: dict[str, int] | None,
    overall_participants: dict[str, object],
) -> tuple[dict, dict[str, int]]:
    """Resolve participants and shares for one line item of a multi-line expense."""
    participant_identifiers = _line_item_participant_identifiers(item, participant_ids)
    if not participant_identifiers:
        raise ValueError(
            f"Line item '{item['description']}' must have at least one participant."
        )

    line_participants, resolved_participant_ids = await _resolve_participants(
        repo,
        tenant_uuid,
        list(participant_identifiers),
    )
    for participant in line_participants:
        overall_participants[str(participant.id)] = participant

    line_split_type = item.get("split_type", split_type)
    line_custom_splits = item.get("custom_splits", custom_splits)
    participant_names_by_id = _participant_name_map(line_participants)
    normalized_custom_splits = _normalize_split_mapping(
        participant_names_by_id,
        line_custom_splits,
    )
    normalized_line_slots = _normalize_split_mapping(
        participant_names_by_id,
        item.get("participant_slots"),
    )

    line_subtotal = round_line_subtotal(
        parse_quantity(item["quantity"]), item["unit_price"]
    )
    line_discount_amount, line_amount = _validate_multi_line_item_discount(
        item, line_subtotal
    )
    shares_by_id = _calculate_line_item_shares(
        line_subtotal,
        resolved_participant_ids,
        line_split_type,
        normalized_custom_splits,
        item["description"],
        slots=normalized_line_slots,
    )

    prepared_item = {
        "description": item["description"],
        "quantity": item["quantity"],
        "unit_price": item["unit_price"],
        "discount_amount": line_discount_amount,
        "amount": line_amount,
        "sort_order": index,
        "split_type": line_split_type,
        "participant_shares": {
            uuid.UUID(pid): amount for pid, amount in shares_by_id.items()
        },
        "participant_slots": {
            uuid.UUID(pid): count
            for pid, count in (normalized_line_slots or {}).items()
        },
    }
    return prepared_item, shares_by_id


def _apply_line_item_discounts(
    prepared_line_items: list[dict],
    line_item_share_maps: list[dict[str, int]],
) -> list[dict[str, int]]:
    """Spread each line item's discount over its participant shares."""
    adjusted_share_maps = [
        _apply_discount_to_share_maps([share_map], prepared_item["discount_amount"])[0]
        for prepared_item, share_map in zip(
            prepared_line_items, line_item_share_maps, strict=False
        )
    ]
    for prepared_item, share_map in zip(
        prepared_line_items, adjusted_share_maps, strict=False
    ):
        prepared_item["participant_shares"] = {
            uuid.UUID(pid): amount for pid, amount in share_map.items()
        }
    return adjusted_share_maps


async def _collect_affected_member_ids(
    db: AsyncSession,
    cash_out,
    cash_out_uuid: uuid.UUID,
) -> set:
    """Collect member ids whose balances change when the expense is reopened."""
    from sqlalchemy import select

    from courtpay_mcp.models.transfer import Transfer

    all_transfers_stmt = select(Transfer).where(Transfer.cash_out_id == cash_out_uuid)
    all_transfers_result = await db.execute(all_transfers_stmt)
    affected_ids = {cash_out.paid_by}
    for t in all_transfers_result.scalars().all():
        if t.from_member_id:
            affected_ids.add(t.from_member_id)
        affected_ids.add(t.to_member_id)
    return affected_ids


async def _recalculate_member_balances(db: AsyncSession, member_ids: set) -> None:
    """Recalculate the balance of every affected member."""
    from courtpay_mcp.services.balance import recalculate

    for mid in member_ids:
        await recalculate(db, mid)
