"""Validating an expense before it is created.

Field-level checks on the line items and the split, and the receipt-text
heuristics that spot a discounted receipt.
"""

import re
import unicodedata
import uuid
from decimal import Decimal

from courtpay_mcp.money import line_subtotal as round_line_subtotal
from courtpay_mcp.money import parse_quantity
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._expense_shares import _validate_participant_slots


def _normalize_split_mapping(
    participants_by_name: dict[str, uuid.UUID],
    custom_splits: dict[str, int] | None,
) -> dict[str, int] | None:
    if custom_splits is None:
        return None
    if not isinstance(custom_splits, dict):
        raise ValueError("Split values must map participant names to integers")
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


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


# The one sentence the user sees when a name repeats: what is wrong, and
# the supported way to express "this person takes two shares".
_DUPLICATE_PARTICIPANTS_HINT = (
    "List each person once; to charge someone for more than one share, "
    "use split_type='custom' (or 'percentage') with the larger amount."
)


def duplicate_participants(names: list[str]) -> list[str]:
    """The names that appear more than once, in first-seen order."""
    seen: set[str] = set()
    duplicates: list[str] = []
    for name in names:
        if name in seen and name not in duplicates:
            duplicates.append(name)
        seen.add(name)
    return duplicates


def duplicate_participants_message(duplicates: list[str]) -> str:
    """The user-facing explanation for a repeated participant."""
    listed = ", ".join(duplicates)
    return (
        f"Participant listed more than once: {listed}. {_DUPLICATE_PARTICIPANTS_HINT}"
    )


def validate_participant_list(
    names: list[str],
    errors: list[str],
    *,
    where: str | None = None,
) -> None:
    """Append an error when a participant is listed more than once."""
    duplicates = duplicate_participants(names)
    if not duplicates:
        return
    message = duplicate_participants_message(duplicates)
    if where:
        message = f"{message} (line item '{where}')"
    errors.append(message)


def _has_weak_payable_marker_with_amount(context: str) -> bool:
    patterns = (
        r"(?:thanh\s*toan|total)\s*[:=-]?\s*\d[\d\s,\.]*\s*(?:k|vnd|d)?",
        r"\d[\d\s,\.]*\s*(?:k|vnd|d)\s*(?:thanh\s*toan|total)",
    )
    return any(re.search(pattern, context) for pattern in patterns)


def _normalize_marker_text(text: str) -> str:
    """Lowercase and strip diacritics so a marker matches however it is typed.

    "phải trả" and "phai tra" are the same row on a receipt, and the model
    writes the notes text itself, so matching the accented spelling only
    dropped the stated total of a receipt described without diacritics.
    """
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.replace("đ", "d").replace("Đ", "D").lower()


def _contains_any(context: str, markers: tuple[str, ...]) -> bool:
    """True when ``context`` mentions any of ``markers``."""
    return any(_normalize_marker_text(marker) in context for marker in markers)


def _receipt_context_text(
    *,
    title: str | None,
    notes: str | None,
    line_items: list[dict] | None,
) -> str:
    """Flatten title, notes and line-item descriptions into one searchable text."""
    context_parts = [title or "", notes or ""]
    if line_items:
        context_parts.extend(str(item.get("description", "")) for item in line_items)
    return _normalize_marker_text(" ".join(context_parts))


def _has_final_payable_marker(context: str) -> bool:
    """True when the text carries a strong or a weak "final payable" marker."""
    return _contains_any(
        context, _STRONG_FINAL_PAYABLE_MARKERS
    ) or _has_weak_payable_marker_with_amount(context)


def _looks_like_discounted_receipt_context(
    *,
    title: str | None,
    notes: str | None,
    line_items: list[dict] | None,
) -> bool:
    context = _receipt_context_text(title=title, notes=notes, line_items=line_items)
    if not _has_final_payable_marker(context):
        return False
    return _contains_any(context, _DISCOUNT_MARKERS) or _contains_any(
        context, _FEE_MARKERS
    )


async def _load_member_name_map(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
) -> dict[str, uuid.UUID]:
    members = await repo.get_by_tenant(tenant_uuid)
    return {member.name: member.id for member in members}


def _validate_split_keys(
    split_type: str,
    participant_names: list[str],
    split_values: dict[str, int],
    errors: list[str],
) -> None:
    """Check that the split keys cover exactly the participants."""
    if set(participant_names) != set(split_values.keys()):
        errors.append(
            f"{split_type.capitalize()} split keys must exactly match participant names."
        )


def _validate_split_total(
    *,
    split_type: str,
    participant_names: list[str],
    split_values: dict[str, int],
    total_amount: int,
    errors: list[str],
) -> bool:
    """Check the numeric total of a custom or percentage split.

    Returns True when ``split_type`` was one of the two handled types.
    """
    if split_type == "custom":
        _validate_custom_split_total(
            participant_names=participant_names,
            split_values=split_values,
            total_amount=total_amount,
            errors=errors,
        )
        return True

    if split_type == "percentage":
        _validate_percentage_split_total(
            participant_names=participant_names,
            split_values=split_values,
            errors=errors,
        )
        return True

    return False


def _validate_custom_split_total(
    *,
    participant_names: list[str],
    split_values: dict[str, int],
    total_amount: int,
    errors: list[str],
) -> None:
    """Check that a custom split sums to the expense total."""
    total_split = sum(split_values.get(name, 0) for name in participant_names)
    if total_split != total_amount:
        errors.append(
            f"Custom split must sum to {total_amount:,} VND; got {total_split:,} VND."
        )


def _validate_percentage_split_total(
    *,
    participant_names: list[str],
    split_values: dict[str, int],
    errors: list[str],
) -> None:
    """Check that a percentage split sums to 100."""
    total_pct = sum(split_values.get(name, 0) for name in participant_names)
    if total_pct != 100:
        errors.append(f"Percentage split must sum to 100; got {total_pct}.")


def _validate_split_config(
    *,
    split_type: str,
    participant_names: list[str],
    split_values: dict[str, int] | None,
    total_amount: int,
) -> list[str]:
    errors: list[str] = []

    if split_type == "equal":
        if split_values:
            errors.append(
                "Equal split does not accept custom_splits; use "
                "split_type='custom' when participants pay different amounts."
            )
        return errors

    if not split_values:
        errors.append(f"{split_type.capitalize()} split requires custom_splits values.")
        return errors

    _validate_split_keys(split_type, participant_names, split_values, errors)

    if not _validate_split_total(
        split_type=split_type,
        participant_names=participant_names,
        split_values=split_values,
        total_amount=total_amount,
        errors=errors,
    ):
        errors.append(f"Unknown split_type: {split_type}")
    return errors


def _track_missing_members(
    member_name_map: dict[str, uuid.UUID],
    missing_members: list[str],
    names: list[str],
) -> None:
    """Record the names that are not linked to a member of the tenant."""
    for name in names:
        if name not in member_name_map and name not in missing_members:
            missing_members.append(name)


def _resolve_line_item_participants(
    item: dict,
    normalized_participants: list[str],
) -> list[str]:
    """Resolve the participant names of one line item."""
    return _dedupe_preserve_order(
        list(
            item.get("participant_names")
            or item.get("participant_ids")
            or normalized_participants
        )
    )


def _validate_line_item_discount(
    description: str,
    discount_amount: int,
    line_subtotal: int,
    errors: list[str],
) -> int | None:
    """Validate the discount of one line item and return its amount."""
    if discount_amount < 0:
        errors.append(f"Line item '{description}' discount_amount cannot be negative.")
        return None
    if discount_amount > line_subtotal:
        errors.append(
            f"Line item '{description}' discount_amount cannot exceed subtotal."
        )
        return None
    return line_subtotal - discount_amount


def _build_normalized_line_item(
    *,
    description: str,
    quantity: Decimal,
    unit_price: int,
    discount_amount: int,
    line_amount: int,
    item_participants: list[str],
    line_split_type: str,
    line_split_values: dict[str, int] | None,
    line_slots: dict[str, int] | None,
) -> dict:
    """Build the normalized representation of a validated line item."""
    return {
        "description": description,
        "quantity": quantity,
        "unit_price": unit_price,
        "discount_amount": discount_amount,
        "amount": line_amount,
        "participant_names": item_participants,
        "split_type": line_split_type,
        "custom_splits": line_split_values,
        "participant_slots": line_slots,
    }


def _validate_line_item_slots(
    *,
    split_type: str,
    participant_names: list[str],
    participant_slots: dict[str, int] | None,
    member_name_map: dict[str, uuid.UUID],
    missing_members: list[str],
    errors: list[str],
) -> None:
    """Validate the slot map of one line item and track its members."""
    if not participant_slots:
        return
    if not isinstance(participant_slots, dict):
        errors.append("participant_slots must map participant names to integers")
        return
    _track_missing_members(
        member_name_map, missing_members, list(participant_slots.keys())
    )
    try:
        _validate_participant_slots(participant_slots, participant_names, split_type)
    except ValueError as exc:
        errors.append(str(exc))


def _validate_line_item_split(
    *,
    line_split_type: str,
    line_split_values: dict[str, int] | None,
    item_participants: list[str],
    line_subtotal: int,
    member_name_map: dict[str, uuid.UUID],
    missing_members: list[str],
    errors: list[str],
) -> None:
    """Track the members of a line item and validate its split configuration."""
    _track_missing_members(member_name_map, missing_members, item_participants)
    if line_split_values:
        _track_missing_members(
            member_name_map, missing_members, list(line_split_values.keys())
        )

    errors.extend(
        _validate_split_config(
            split_type=line_split_type,
            participant_names=item_participants,
            split_values=line_split_values,
            total_amount=line_subtotal,
        )
    )


def _parse_line_item_quantity_and_price(item: dict) -> tuple[Decimal, int]:
    """Read the quantity and unit price of one line item."""
    quantity = parse_quantity(item.get("quantity", 1) or 0)
    unit_price = int(item.get("unit_price", 0) or 0)
    return quantity, unit_price


def _validate_line_item_header(
    description: str | None,
    quantity: Decimal,
    unit_price: int,
    errors: list[str],
) -> bool:
    """Check the mandatory fields of one line item.

    Returns True when the header is usable.
    """
    if not description or unit_price <= 0:
        errors.append(
            "Each line item must include description and positive unit_price."
        )
        return False
    if quantity <= 0:
        errors.append(
            f"Line item '{description}' must have quantity greater than zero."
        )
        return False
    return True


def _validate_line_item(
    item: dict,
    *,
    split_type: str,
    custom_splits: dict[str, int] | None,
    normalized_participants: list[str],
    member_name_map: dict[str, uuid.UUID],
    missing_members: list[str],
    errors: list[str],
) -> tuple[dict | None, int | None]:
    """Validate one line item of a multi-line cash-out draft.

    Returns the normalized line item and its amount, or (None, None) when the
    line item is invalid and must be skipped.
    """
    description = item.get("description")
    quantity, unit_price = _parse_line_item_quantity_and_price(item)
    if not _validate_line_item_header(description, quantity, unit_price, errors):
        return None, None

    validate_participant_list(
        list(
            item.get("participant_names")
            or item.get("participant_ids")
            or normalized_participants
        ),
        errors,
        where=str(description),
    )
    item_participants = _resolve_line_item_participants(item, normalized_participants)
    if not item_participants:
        errors.append(f"Line item '{description}' must have at least one participant.")

    line_split_type = item.get("split_type", split_type)
    line_split_values = item.get("custom_splits", custom_splits)
    line_slots = item.get("participant_slots") or None
    discount_amount = int(item.get("discount_amount", 0) or 0)
    line_subtotal = round_line_subtotal(quantity, unit_price)
    line_amount = _validate_line_item_discount(
        description, discount_amount, line_subtotal, errors
    )
    if line_amount is None:
        return None, None

    _validate_line_item_split(
        line_split_type=line_split_type,
        line_split_values=line_split_values,
        item_participants=item_participants,
        line_subtotal=line_subtotal,
        member_name_map=member_name_map,
        missing_members=missing_members,
        errors=errors,
    )

    _validate_line_item_slots(
        split_type=line_split_type,
        participant_names=item_participants,
        participant_slots=line_slots,
        member_name_map=member_name_map,
        missing_members=missing_members,
        errors=errors,
    )

    normalized_line_item = _build_normalized_line_item(
        description=description,
        quantity=quantity,
        unit_price=unit_price,
        discount_amount=discount_amount,
        line_amount=line_amount,
        item_participants=item_participants,
        line_split_type=line_split_type,
        line_split_values=line_split_values,
        line_slots=line_slots,
    )
    return normalized_line_item, line_amount


def _collect_valid_line_items(
    *,
    line_items: list[dict],
    split_type: str,
    custom_splits: dict[str, int] | None,
    normalized_participants: list[str],
    member_name_map: dict[str, uuid.UUID],
    missing_members: list[str],
    errors: list[str],
) -> tuple[list[dict], int]:
    """Normalize every valid line item and sum up their amounts."""
    normalized_line_items: list[dict] = []
    line_item_total = 0
    for item in line_items:
        normalized_line_item, line_amount = _validate_line_item(
            item,
            split_type=split_type,
            custom_splits=custom_splits,
            normalized_participants=normalized_participants,
            member_name_map=member_name_map,
            missing_members=missing_members,
            errors=errors,
        )
        if normalized_line_item is None:
            continue
        line_item_total += line_amount
        normalized_line_items.append(normalized_line_item)
    return normalized_line_items, line_item_total


def _resolve_computed_total(
    *,
    line_item_total: int,
    total_amount: int | None,
    title: str | None,
    notes: str | None,
    line_items: list[dict],
) -> tuple[int, bool]:
    """Decide whether the receipt's final payable total replaces the subtotal.

    Returns the total to use and whether the provided total was adopted.
    """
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
        return provided_total_amount, True
    return line_item_total, False


def _validate_line_items(
    *,
    line_items: list[dict],
    split_type: str,
    custom_splits: dict[str, int] | None,
    total_amount: int | None,
    title: str | None,
    notes: str | None,
    normalized_participants: list[str],
    member_name_map: dict[str, uuid.UUID],
    errors: list[str],
    missing_members: list[str],
    warnings: list[str],
) -> tuple[list[dict], int]:
    """Validate the line items of a cash-out draft and compute its total."""
    if len(line_items) == 0:
        errors.append("At least one line item is required.")

    normalized_line_items, line_item_total = _collect_valid_line_items(
        line_items=line_items,
        split_type=split_type,
        custom_splits=custom_splits,
        normalized_participants=normalized_participants,
        member_name_map=member_name_map,
        missing_members=missing_members,
        errors=errors,
    )

    computed_total, used_provided_total = _resolve_computed_total(
        line_item_total=line_item_total,
        total_amount=total_amount,
        title=title,
        notes=notes,
        line_items=line_items,
    )
    if used_provided_total:
        warnings.append(
            "Used final payable total_amount instead of raw line-item subtotal because receipt context indicates discount or total adjustment."
        )
    elif total_amount and int(total_amount) != line_item_total:
        # The stated total is not the number being written. Say so, so the
        # caller asks instead of recording a total the user never confirmed
        # (the receipt may carry VAT or a discount the line items miss).
        warnings.append(
            f"Given total_amount {int(total_amount):,} VND does not match the "
            f"line-item total {line_item_total:,} VND; the line-item total is used. "
            "Confirm the amount with the user before creating."
        )
    return normalized_line_items, computed_total


def _validate_simple_cash_out_fields(
    *,
    title: str | None,
    computed_total: int,
    normalized_participants: list[str],
    errors: list[str],
) -> None:
    """Check the mandatory fields of a single-line cash-out draft."""
    if not title:
        errors.append("Simple cash out requires a title.")
    if computed_total <= 0:
        errors.append("Simple cash out requires a positive total_amount.")
    if not normalized_participants:
        errors.append("Simple cash out requires participant_names.")


def _validate_simple_cash_out_payer(
    *,
    normalized_participants: list[str],
    paid_by_name: str,
    errors: list[str],
) -> None:
    """Check that the payer takes part in a single-line cash-out draft."""
    if normalized_participants and paid_by_name not in normalized_participants:
        errors.append(f"Payer '{paid_by_name}' must be a participant.")


def _validate_simple_cash_out(
    *,
    title: str | None,
    total_amount: int | None,
    split_type: str,
    custom_splits: dict[str, int] | None,
    normalized_participants: list[str],
    paid_by_name: str,
    member_name_map: dict[str, uuid.UUID],
    errors: list[str],
    missing_members: list[str],
) -> int:
    """Validate a single-line cash-out draft and compute its total."""
    computed_total = int(total_amount or 0)
    _validate_simple_cash_out_fields(
        title=title,
        computed_total=computed_total,
        normalized_participants=normalized_participants,
        errors=errors,
    )

    _track_missing_members(member_name_map, missing_members, normalized_participants)
    if custom_splits:
        _track_missing_members(
            member_name_map, missing_members, list(custom_splits.keys())
        )

    errors.extend(
        _validate_split_config(
            split_type=split_type,
            participant_names=normalized_participants,
            split_values=custom_splits,
            total_amount=computed_total,
        )
    )

    _validate_simple_cash_out_payer(
        normalized_participants=normalized_participants,
        paid_by_name=paid_by_name,
        errors=errors,
    )
    return computed_total


def _validate_multi_line_items(line_items: list[dict]) -> None:
    """Validate the raw line items of a multi-line expense."""
    if not line_items:
        raise ValueError("At least one line item is required.")

    for item in line_items:
        if "description" not in item or "unit_price" not in item:
            raise ValueError("Each line item must have 'description' and 'unit_price'.")
        item.setdefault("quantity", 1)


def _validate_multi_line_item_discount(
    item: dict,
    line_subtotal: int,
) -> tuple[int, int]:
    """Validate the discount of one line item and return (discount, amount)."""
    line_discount_amount = int(item.get("discount_amount", 0) or 0)
    if line_discount_amount < 0:
        raise ValueError(
            f"Line item '{item['description']}' discount_amount cannot be negative."
        )
    if line_discount_amount > line_subtotal:
        raise ValueError(
            f"Line item '{item['description']}' discount_amount cannot exceed subtotal."
        )
    return line_discount_amount, line_subtotal - line_discount_amount


_DISCOUNT_MARKERS = (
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

_FEE_MARKERS = (
    "vat",
    "tax",
    "service fee",
    "phí dịch vụ",
)

_STRONG_FINAL_PAYABLE_MARKERS = (
    "phải trả",
    "final payable",
    "grand total",
)
