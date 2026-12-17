"""Recurring expense MCP adapters for the backend API."""

from __future__ import annotations

from uuid import UUID

from courtpay_mcp import backend
from courtpay_mcp.tenant_context import get_member_id
from courtpay_mcp.tools._member_resolver import resolve_member, resolve_member_id
from courtpay_mcp.tools._response import fail, ok


async def list_recurring(
    tenant_id: str,
    is_active: bool | None = None,
    category: str | None = None,
    title_search: str | None = None,
) -> dict:
    templates = await backend.paginate(
        f"/api/tenants/{tenant_id}/recurring",
        params={
            "is_active": is_active,
            "category": category,
            "title_search": title_search,
        },
        tenant_id=tenant_id,
    )
    if templates:
        members = await backend.paginate(
            f"/api/tenants/{tenant_id}/members", tenant_id=tenant_id
        )
        names = {member["id"]: member["name"] for member in members}
        for template in templates:
            template["paid_by_name"] = names.get(template["paid_by"], "Unknown")
    return ok(
        f"{len(templates)} recurring expense(s) found", {"recurring": templates}
    )


async def _template_lines(
    tenant_id: str,
    actor_id: str,
    payer_id: str,
    resolved: dict[str, str],
    items: list[dict],
    participant_names: list[str] | None,
    split_type: str,
) -> list[dict]:
    """Translate participant names and split keys once per distinct identifier."""

    async def member_id(identifier: str) -> str:
        if not isinstance(identifier, str) or not identifier.strip():
            raise ValueError("Participants must be non-empty member names or IDs.")
        if identifier not in resolved:
            resolved[identifier] = await resolve_member_id(
                tenant_id, identifier, member_id=actor_id
            )
        return resolved[identifier]

    default_ids = None
    lines = []
    for item in items:
        names = item.get("participant_names", item.get("participant_ids"))
        if names is not None and not isinstance(names, list):
            raise ValueError("participant_names must be a list of names or IDs.")
        names = names or participant_names
        if names:
            ids = [await member_id(name) for name in names]
        else:
            # The HTTP API stores explicit IDs. Snapshot the legacy non-payer
            # default once, even if multiple lines omit their participants.
            if default_ids is None:
                members = await backend.paginate(
                    f"/api/tenants/{tenant_id}/members",
                    tenant_id=tenant_id,
                    member_id=actor_id,
                )
                default_ids = [
                    member["id"]
                    for member in members
                    if member["id"] != payer_id and not member.get("archived_at")
                ]
            ids = default_ids

        line = dict(item)
        line.pop("participant_names", None)
        line["participant_ids"] = ids
        strategy = line.setdefault("split_type", split_type)
        # create_multi_line_expense calls both kinds of split map custom_splits.
        splits = line.pop("custom_splits", None)
        if splits is not None and strategy in ("custom", "percentage"):
            field = "custom_amounts" if strategy == "custom" else "percentages"
            line.setdefault(field, splits)
        for field in ("custom_amounts", "percentages", "participant_slots"):
            values = line.get(field)
            if not isinstance(values, dict):
                # Leave absent or malformed values to the backend schema.
                continue
            by_id = {await member_id(name): value for name, value in values.items()}
            if len(by_id) != len(values):
                raise ValueError(f"Duplicate member in {field}.")
            line[field] = by_id
        lines.append(line)
    return lines


async def create_recurring(
    tenant_id: str,
    created_by_name: str,
    paid_by_name: str,
    title: str,
    category: str,
    total_amount: int,
    cron_pattern: str,
    line_items: list[dict] | None = None,
    split_type: str = "equal",
    participant_names: list[str] | None = None,
    discount_amount: int = 0,
    *,
    requester_member_id: str | None = None,
) -> dict:
    actor_id = requester_member_id or get_member_id()
    creator = await resolve_member(tenant_id, created_by_name, member_id=actor_id)
    if creator["id"] != actor_id:
        raise ValueError("created_by_name must identify the signed-in member.")
    payer = (
        creator
        if paid_by_name == created_by_name
        else await resolve_member(tenant_id, paid_by_name, member_id=actor_id)
    )
    items = line_items or [
        {"description": title, "quantity": 1, "unit_price": total_amount + discount_amount}
    ]
    lines = await _template_lines(
        tenant_id,
        actor_id,
        payer["id"],
        {created_by_name: actor_id, paid_by_name: payer["id"]},
        items,
        participant_names,
        split_type,
    )
    template = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/recurring",
        json={
            "paid_by": payer["id"],
            "title": title,
            "category": category,
            "line_items": lines,
            "discount_amount": discount_amount,
            "cron_pattern": cron_pattern,
        },
        tenant_id=tenant_id,
        member_id=actor_id,
    )
    template["paid_by_name"] = payer["name"]
    return ok(
        f"Recurring expense '{template['title']}' created: "
        f"{template['total_amount']:,} VND, {template['cron_pattern']}",
        template,
    )


async def update_recurring(
    tenant_id: str,
    recurring_id: str,
    title: str | None = None,
    category: str | None = None,
    total_amount: int | None = None,
    cron_pattern: str | None = None,
    *,
    requester_member_id: str | None = None,
) -> dict:
    updates = {
        key: value
        for key, value in {
            "title": title,
            "category": category,
            "total_amount": total_amount,
            "cron_pattern": cron_pattern,
        }.items()
        if value is not None
    }
    if not updates:
        return fail("No changes specified.")
    template = await backend.request(
        "PATCH",
        f"/api/tenants/{tenant_id}/recurring/{UUID(recurring_id)}",
        json=updates,
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok(f"Recurring expense '{template['title']}' updated.", template)


async def toggle_recurring(
    tenant_id: str,
    recurring_id: str,
    *,
    requester_member_id: str | None = None,
) -> dict:
    template = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/recurring/{UUID(recurring_id)}/toggle",
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    state = "ACTIVE" if template["is_active"] else "PAUSED"
    return ok(f"Recurring expense '{template['title']}' is now {state}.", template)


async def delete_recurring(
    tenant_id: str,
    recurring_id: str,
    *,
    requester_member_id: str | None = None,
) -> dict:
    path = f"/api/tenants/{tenant_id}/recurring/{UUID(recurring_id)}"
    # DELETE returns 204, so read the title before removing the template.
    template = await backend.request(
        "GET", path, tenant_id=tenant_id, member_id=requester_member_id
    )
    await backend.request(
        "DELETE", path, tenant_id=tenant_id, member_id=requester_member_id
    )
    return ok(
        f"Recurring expense '{template['title']}' deleted.",
        {"id": template["id"], "title": template["title"], "deleted": True},
    )


async def execute_recurring(
    tenant_id: str,
    recurring_id: str,
    *,
    requester_member_id: str | None = None,
) -> dict:
    result = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/recurring/{UUID(recurring_id)}/execute",
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    data = {
        "cash_out_id": result["cash_out_id"],
        "source_recurring_id": result["recurring_id"],
        "next_run": result["next_run"],
    }
    # Execution is committed. Keep its ID even if the detail lookup fails so
    # the caller doesn't repeat a successful, non-idempotent charge.
    try:
        expense = await backend.request(
            "GET",
            f"/api/tenants/{tenant_id}/cash-outs/{result['cash_out_id']}",
            tenant_id=tenant_id,
            member_id=requester_member_id,
        )
        for key in ("title", "category", "total_amount", "status", "paid_by"):
            data[key] = expense[key]
        payer = await resolve_member(
            tenant_id, expense["paid_by"], member_id=requester_member_id
        )
        data["paid_by_name"] = payer["name"]
    except backend.BackendError as exc:
        return ok(f"Expense created. Could not fetch all expense details: {exc}", data)
    return ok(
        f"Expense created from recurring: {data['title']} ({data['total_amount']:,} VND)",
        data,
    )
