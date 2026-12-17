"""Project backend cash-outs and their line splits onto the MCP response shapes."""

from collections import defaultdict
from uuid import UUID

from courtpay_mcp import backend
from courtpay_mcp.tools._member_resolver import resolve_member
from courtpay_mcp.tools._response import ok


def cash_out_path(tenant_id: str, cash_out_id: str) -> str:
    return f"/api/tenants/{tenant_id}/cash-outs/{UUID(cash_out_id)}"


async def member_names(
    tenant_id: str, member_id: str | None = None
) -> dict[str, str]:
    members = await backend.paginate(
        f"/api/tenants/{tenant_id}/members", tenant_id=tenant_id, member_id=member_id
    )
    return {member["id"]: member["name"] for member in members}


def line_detail(item: dict) -> dict:
    return {
        "description": item["description"],
        "quantity": item["quantity"],
        "unit_price": item["unit_price"],
        "discount_amount": item["discount_amount"],
        "amount": item["amount"],
    }


def aggregate_shares(
    lines: list[dict], names: dict[str, str], *, preview: bool = False
) -> list[dict]:
    """Sum backend-calculated amounts; dry runs call their split rows 'shares'."""
    rows_key = "shares" if preview else "splits"
    totals: dict[str, int] = defaultdict(int)
    for line in lines:
        for split in line[rows_key]:
            totals[split["member_id"]] += split["share_amount"]
    result = []
    for member_id, amount in totals.items():
        share = {"name": names.get(member_id, "Unknown"), "amount": amount}
        if not preview:
            share["member_id"] = member_id
        result.append(share)
    return result


def approval_tally(row: dict) -> dict:
    return {
        "approvals_required": row["approvals_required"],
        "approvals_count": row["approvals_count"],
        "rejections_count": row["rejections_count"],
    }


def _summary(row: dict, names: dict[str, str]) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "category": row["category"],
        "total_amount": row["total_amount"],
        "status": row["status"],
        "paid_by_name": names.get(row["paid_by"], "Unknown"),
        "created_at": row["created_at"],
    }


async def list_expenses(
    tenant_id: str,
    status: str | None = None,
    category: str | None = None,
    title_search: str | None = None,
    paid_by_name: str | None = None,
) -> dict:
    params = {"category": category, "title_search": title_search}
    if status is None:
        params["exclude_status"] = "cancelled"
    else:
        params["status"] = status
    names = {}
    if paid_by_name:
        payer = await resolve_member(tenant_id, paid_by_name)
        params["paid_by"] = payer["id"]
        names[payer["id"]] = payer["name"]

    rows = await backend.paginate(
        f"/api/tenants/{tenant_id}/cash-outs", params=params, tenant_id=tenant_id
    )
    if rows and not names:
        names = await member_names(tenant_id)
    expenses = [_summary(row, names) for row in rows]
    return ok(f"Listed {len(expenses)} expenses", {"expenses": expenses})


async def get_expense_detail(tenant_id: str, cash_out_id: str) -> dict:
    row = await backend.request(
        "GET", cash_out_path(tenant_id, cash_out_id), tenant_id=tenant_id
    )
    names = await member_names(tenant_id)
    lines = row["line_items"]
    return ok(
        "Expense detail",
        {
            **_summary(row, names),
            "created_by_name": names.get(row["created_by"], "Unknown"),
            "notes": row.get("notes"),
            "line_items": [line_detail(item) for item in lines],
            "shares": aggregate_shares(lines, names),
            **approval_tally(row),
        },
    )
