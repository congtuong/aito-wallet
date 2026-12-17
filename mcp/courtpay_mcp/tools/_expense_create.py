"""Submit the same named expense draft to the backend for preview or creation."""

from courtpay_mcp import backend
from courtpay_mcp.tenant_context import get_member_id
from courtpay_mcp.tools._expense_detail import aggregate_shares
from courtpay_mcp.tools._expense_members import (
    MissingMembers,
    line_payload,
    resolve_draft_members,
)
from courtpay_mcp.tools._expense_validation import preview
from courtpay_mcp.tools._response import ok


def _named_lines(
    line_items: list[dict] | None,
    title: str | None,
    total_amount: int | None,
    split_type: str,
    participant_names: list[str],
    custom_splits: dict[str, int] | None,
    discount_amount: int = 0,
) -> list[dict]:
    """Expand the MCP shorthand and per-line overrides before resolving names."""
    if line_items is None:
        if not title:
            raise ValueError("Simple cash out requires a title.")
        if total_amount is None or total_amount <= 0:
            raise ValueError("Simple cash out requires a positive total_amount.")
        if discount_amount < 0:
            raise ValueError("discount_amount cannot be negative.")
        # The backend subtracts the cash-out discount from the gross line price.
        line_items = [{"description": title, "unit_price": total_amount + discount_amount}]
    if not line_items:
        raise ValueError("At least one line item is required.")

    lines = []
    for item in line_items:
        if not item.get("description") or "unit_price" not in item:
            raise ValueError("Each line item must include description and unit_price.")
        lines.append(
            {
                "description": item["description"],
                "quantity": item.get("quantity", 1),
                "unit_price": item["unit_price"],
                "discount_amount": item.get("discount_amount", 0),
                "participant_names": (
                    item.get("participant_names")
                    or item.get("participant_ids")
                    or participant_names
                ),
                "split_type": item.get("split_type", split_type),
                "custom_splits": item.get("custom_splits", custom_splits),
                "participant_slots": item.get("participant_slots"),
            }
        )
    return lines


async def _submit(
    tenant_id: str,
    created_by_name: str,
    paid_by_name: str,
    title: str | None,
    category: str,
    notes: str | None,
    lines: list[dict],
    *,
    requester_member_id: str | None,
    discount_amount: int = 0,
    confirmed_total: int | None = None,
    validate: bool = False,
) -> tuple[dict, dict[str, str]]:
    actor = requester_member_id or get_member_id()
    ids, names = await resolve_draft_members(
        tenant_id, actor, created_by_name, paid_by_name, lines
    )
    payload = {
        "paid_by": ids[paid_by_name],
        "title": title,
        "category": category,
        "notes": notes,
        "discount_amount": discount_amount,
        "line_items": [line_payload(line, ids) for line in lines],
    }
    if confirmed_total is not None:
        payload["total_amount"] = confirmed_total
    path = f"/api/tenants/{tenant_id}/cash-outs"
    response = await backend.request(
        "POST",
        f"{path}/validate" if validate else path,
        tenant_id=tenant_id,
        member_id=actor,
        json=payload,
    )
    return response, names


def _created(row: dict, names: dict[str, str]) -> dict:
    return ok(
        f"Created expense: {row['title']}",
        {
            "cash_out_id": row["id"],
            "title": row["title"],
            "category": row["category"],
            "total_amount": row["total_amount"],
            "discount_amount": row["discount_amount"],
            "status": row["status"],
            "paid_by_name": names[row["paid_by"]],
            "shares": aggregate_shares(row["line_items"], names),
        },
    )


async def create_expense(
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
    *,
    requester_member_id: str | None = None,
    discount_amount: int = 0,
) -> dict:
    lines = _named_lines(
        None, title, total_amount, split_type, participant_names, custom_splits, discount_amount
    )
    row, names = await _submit(
        tenant_id, created_by_name, paid_by_name, title, category, notes, lines,
        requester_member_id=requester_member_id,
        discount_amount=discount_amount,
        confirmed_total=total_amount,
    )
    return _created(row, names)


async def create_multi_line_expense(
    tenant_id: str,
    created_by_name: str,
    paid_by_name: str,
    line_items: list[dict],
    split_type: str,
    participant_names: list[str],
    category: str = "other",
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
    title: str | None = None,
    discount_amount: int = 0,
    total_amount: int | None = None,
    *,
    requester_member_id: str | None = None,
) -> dict:
    lines = _named_lines(
        line_items, title, None, split_type, participant_names, custom_splits,
        discount_amount,
    )
    row, names = await _submit(
        tenant_id, created_by_name, paid_by_name, title, category, notes, lines,
        requester_member_id=requester_member_id,
        discount_amount=discount_amount,
        confirmed_total=total_amount,
    )
    return _created(row, names)


async def validate_cash_out(
    tenant_id: str,
    *,
    created_by_name: str,
    paid_by_name: str,
    category: str,
    split_type: str = "equal",
    participant_names: list[str] | None = None,
    title: str | None = None,
    total_amount: int | None = None,
    line_items: list[dict] | None = None,
    custom_splits: dict[str, int] | None = None,
    notes: str | None = None,
    discount_amount: int = 0,
    requester_member_id: str | None = None,
) -> dict:
    participants = participant_names or []
    draft = {
        "created_by_name": created_by_name,
        "paid_by_name": paid_by_name,
        "title": title,
        "category": category,
        "split_type": split_type,
        "participant_names": participants,
        "custom_splits": custom_splits,
        "line_items": [],
        "total_amount": total_amount,
        "discount_amount": discount_amount,
        "notes": notes,
    }
    missing = []
    errors = []
    try:
        lines = _named_lines(
            line_items or None, title, total_amount, split_type, participants,
            custom_splits, discount_amount,
        )
        if line_items:
            draft["line_items"] = lines
        result, names = await _submit(
            tenant_id, created_by_name, paid_by_name, title, category, notes, lines,
            requester_member_id=requester_member_id,
            discount_amount=discount_amount,
            confirmed_total=total_amount,
            validate=True,
        )
    except MissingMembers as exc:
        missing = exc.names
    except backend.BackendError as exc:
        if exc.status_code not in (400, 409, 422):
            raise
        errors = [f"{field['loc']}: {field['message']}" for field in exc.fields] or [str(exc)]
    except ValueError as exc:
        errors = [str(exc)]
    else:
        return preview(result, draft, names)

    # Missing IDs prevent a backend dry run. Never calculate totals or splits
    # locally: report only the confirmed total already supplied by the caller.
    computed_total = total_amount or 0
    draft["total_amount"] = computed_total
    return {
        "ok": False,
        "missing_members": missing,
        "computed_total": computed_total,
        "errors": errors,
        "warnings": [],
        "shares": [],
        "line_item_shares": [],
        "normalized_draft": draft,
    }
