"""Expense tools over the backend API. All ledger changes happen in the backend."""

from courtpay_mcp import backend
from courtpay_mcp.tools._expense_create import (
    create_expense,
    create_multi_line_expense,
    validate_cash_out,
)
from courtpay_mcp.tools._expense_detail import (
    cash_out_path,
    get_expense_detail,
    list_expenses,
    member_names,
)
from courtpay_mcp.tools._expense_vote import cast_expense_vote
from courtpay_mcp.tools._member_resolver import resolve_member
from courtpay_mcp.tools._response import fail, ok

__all__ = [
    "cancel_expense",
    "cast_expense_vote",
    "close_expense",
    "create_expense",
    "create_multi_line_expense",
    "delete_expense",
    "get_expense_detail",
    "list_expenses",
    "reopen_expense",
    "update_expense",
    "update_expense_payer",
    "validate_cash_out",
]


async def update_expense(
    tenant_id: str,
    cash_out_id: str,
    title: str | None = None,
    category: str | None = None,
    notes: str | None = None,
    *,
    requester_member_id: str | None = None,
) -> dict:
    changes = {
        key: value
        for key, value in {"title": title, "category": category, "notes": notes}.items()
        if value is not None
    }
    if not changes:
        return fail("No changes specified.")
    row = await backend.request(
        "PATCH",
        cash_out_path(tenant_id, cash_out_id),
        tenant_id=tenant_id,
        member_id=requester_member_id,
        json=changes,
    )
    return ok(
        "Expense updated",
        {
            "cash_out_id": row["id"],
            "title": row["title"],
            "category": row["category"],
            "notes": row.get("notes"),
        },
    )


async def update_expense_payer(
    tenant_id: str,
    cash_out_id: str,
    new_paid_by_name: str,
    *,
    requester_member_id: str | None = None,
) -> dict:
    payer = await resolve_member(tenant_id, new_paid_by_name, member_id=requester_member_id)
    row = await backend.request(
        "PATCH",
        cash_out_path(tenant_id, cash_out_id),
        tenant_id=tenant_id,
        member_id=requester_member_id,
        json={"paid_by": payer["id"]},
    )
    return ok(
        "Payer updated",
        {"cash_out_id": row["id"], "new_paid_by_name": payer["name"]},
    )


async def _transition(
    tenant_id: str, cash_out_id: str, action: str, requester_member_id: str | None
) -> dict:
    row = await backend.request(
        "POST",
        f"{cash_out_path(tenant_id, cash_out_id)}/{action}",
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return {"cash_out_id": row["id"], "status": row["status"]}


async def close_expense(
    tenant_id: str, cash_out_id: str, *, requester_member_id: str | None = None
) -> dict:
    data = await _transition(tenant_id, cash_out_id, "close", requester_member_id)
    message = "Expense closed, balances updated"
    try:
        transfers = await backend.paginate(
            f"/api/transfers/{tenant_id}",
            params={"cash_out_id": data["cash_out_id"], "exclude_status": "cancelled"},
            tenant_id=tenant_id,
            member_id=requester_member_id,
        )
        names = {}
        if any(
            not t.get("from_member_name") or not t.get("to_member_name")
            for t in transfers
        ):
            names = await member_names(tenant_id, requester_member_id)
    except backend.BackendError as exc:
        # The close has committed. Do not invite a retry of the mutation.
        data["transfers"] = None
        return ok(f"{message}. Could not load transfers: {exc}", data)
    data["transfers"] = [
        {
            "id": t["id"],
            "from_name": t.get("from_member_name") or names.get(t["from_member_id"], "Unknown"),
            "to_name": t.get("to_member_name") or names.get(t["to_member_id"], "Unknown"),
            "amount": t["amount"],
        }
        for t in transfers
    ]
    return ok(message, data)


async def cancel_expense(
    tenant_id: str, cash_out_id: str, *, requester_member_id: str | None = None
) -> dict:
    data = await _transition(tenant_id, cash_out_id, "cancel", requester_member_id)
    return ok("Expense cancelled", data)


async def reopen_expense(
    tenant_id: str, cash_out_id: str, *, requester_member_id: str | None = None
) -> dict:
    data = await _transition(tenant_id, cash_out_id, "reopen", requester_member_id)
    return ok("Expense reopened for editing", data)


async def delete_expense(
    tenant_id: str, cash_out_id: str, *, requester_member_id: str | None = None
) -> dict:
    await backend.request(
        "DELETE",
        cash_out_path(tenant_id, cash_out_id),
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok("Expense deleted", {"cash_out_id": cash_out_id, "deleted": True})
