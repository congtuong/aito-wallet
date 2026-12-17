"""Settlement tools backed by the tenant settlement API."""

from uuid import UUID

from courtpay_mcp import backend
from courtpay_mcp.tenant_context import get_member_id
from courtpay_mcp.tools._member_resolver import resolve_member_id
from courtpay_mcp.tools._response import ok
from courtpay_mcp.tools._settlement_batches import (
    batch_summary,
    qr_batch,
    read_batches,
)


async def get_my_debts_by_creditor(tenant_id: str) -> dict:
    """Outgoing obligations only, before netting against incoming debts."""
    rows = await backend.request(
        "GET",
        f"/api/tenants/{tenant_id}/settlements/debt-pairs",
        tenant_id=tenant_id,
        member_id=get_member_id(),
    )
    creditors = [
        {
            "to_member_id": row["to_member_id"],
            "to_member_name": row["to_member_name"],
            "remaining_amount": row["remaining_amount"],
            "transfer_count": row["transfer_count"],
        }
        for row in rows
    ]
    return ok(
        f"{len(creditors)} creditor(s) owed" if creditors else "This member owes nothing",
        {
            "total_remaining": sum(row["remaining_amount"] for row in creditors),
            "creditors": creditors,
        },
    )


async def get_debts_owed_to_me(tenant_id: str) -> dict:
    """Incoming obligations only, grouped by debtor."""
    data = await backend.request(
        "GET",
        f"/api/tenants/{tenant_id}/settlements/all-pairs",
        tenant_id=tenant_id,
        member_id=get_member_id(),
    )
    rows = data.get("owed_by", []) if isinstance(data, dict) else []
    debtors = [
        {
            "from_member_id": row["to_member_id"],
            "from_member_name": row["to_member_name"],
            "remaining_amount": row["remaining_amount"],
            "transfer_count": row["transfer_count"],
        }
        for row in rows
    ]
    return ok(
        f"{len(debtors)} debtor(s) owe you"
        if debtors
        else "Nobody owes this member",
        {
            "total_remaining": sum(row["remaining_amount"] for row in debtors),
            "debtors": debtors,
        },
    )


async def get_pairwise_debts(tenant_id: str) -> dict:
    """The backend nets each pair and filters the result for the caller."""
    pairs = await backend.request(
        "GET",
        f"/api/tenants/{tenant_id}/settlements/simplified",
        tenant_id=tenant_id,
        member_id=get_member_id(),
    )
    return ok(
        f"{len(pairs)} pairwise debt(s) found",
        {
            "definition": "pairwise_net_open_transfers",
            "total_amount": sum(pair["net_amount"] for pair in pairs),
            "pairs": pairs,
        },
    )


async def settle_all_debts(
    tenant_id: str,
    to_member_identifier: str,
    bank_config_id: str | None = None,
) -> dict:
    """Create or reuse a batch for the caller's debts to one creditor."""
    actor = get_member_id()
    creditor_id = await resolve_member_id(
        tenant_id, to_member_identifier, member_id=actor
    )
    payload = {"to_member_id": creditor_id}
    if bank_config_id:
        payload["bank_config_id"] = bank_config_id
    response = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/settlements",
        json=payload,
        tenant_id=tenant_id,
        member_id=actor,
    )
    batch = qr_batch(response)
    message = (
        f"Settlement batch: {batch['total_amount']:,} VND "
        f"across {batch['transfer_count']} transfers"
    )
    if not batch["qr_payload"]:
        message += ". No payment QR is available for this batch."
    return ok(message, batch)


async def settle_all_debts_from_debtor(
    tenant_id: str,
    from_member_identifier: str,
    bank_config_id: str | None = None,
) -> dict:
    """Create or reuse a batch for all debts one debtor owes the caller."""
    actor = get_member_id()
    debtor_id = await resolve_member_id(
        tenant_id, from_member_identifier, member_id=actor
    )
    payload = {"from_member_id": debtor_id, "to_member_id": actor}
    if bank_config_id:
        payload["bank_config_id"] = bank_config_id
    response = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/settlements",
        json=payload,
        tenant_id=tenant_id,
        member_id=actor,
    )
    batch = qr_batch(response)
    message = (
        f"Settlement batch: {batch['total_amount']:,} VND "
        f"across {batch['transfer_count']} transfers"
    )
    if not batch["qr_payload"]:
        message += ". No payment QR is available for this batch."
    return ok(message, batch)


async def bulk_create_net_settlements(
    tenant_id: str,
    scope: str,
    bank_config_id: str | None = None,
) -> dict:
    """Ask the backend to net and settle all pairs in the requested scope."""
    payload = {"scope": scope.strip().lower()}
    if bank_config_id:
        payload["bank_config_id"] = bank_config_id
    responses = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/settlements/bulk-create",
        json=payload,
        tenant_id=tenant_id,
        member_id=get_member_id(),
    )
    if not responses:
        return ok("No simplified debts to settle", {"batches": []})
    return ok(
        f"{len(responses)} net settlement batch(es)",
        {"batches": [qr_batch(response) for response in responses]},
    )


async def confirm_settlement(tenant_id: str, batch_id: str) -> dict:
    """Confirm the outstanding amount, not the batch's original face value."""
    path = f"/api/tenants/{tenant_id}/settlements/{UUID(batch_id)}"
    detail = await read_batches(tenant_id, path)
    before = detail["batch"]
    if before["status"] == "paid":
        return ok("Batch already paid", {"batch_id": before["id"], "status": "paid"})

    amount = before["remaining_amount"]
    after = await backend.request(
        "POST",
        f"{path}/confirm",
        json={"paid_amount": amount},
        tenant_id=tenant_id,
        member_id=get_member_id(),
    )
    # The backend unlinks completed transfers and zeroes totals on full payment.
    completed = before["transfer_count"]
    if after["status"] == "pending":
        # More transfers may have joined between the detail GET and confirmation.
        completed = len(set(before["transfer_ids"]).difference(after["transfer_ids"]))
    return ok(
        f"Settlement payment confirmed: {completed} transfers completed",
        {
            "batch_id": after["id"],
            "status": after["status"],
            "total_amount": amount,
            "completed_count": completed,
        },
    )


async def cancel_settlement(tenant_id: str, batch_id: str) -> dict:
    batch = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/settlements/{UUID(batch_id)}/cancel",
        tenant_id=tenant_id,
        member_id=get_member_id(),
    )
    return ok(
        "Settlement batch cancelled",
        {"batch_id": batch["id"], "status": batch["status"]},
    )


async def list_settlements(tenant_id: str, status: str | None = None) -> dict:
    rows = await read_batches(
        tenant_id, f"/api/tenants/{tenant_id}/settlements", status=status
    )
    return ok(
        f"{len(rows)} settlement batch(es) found",
        {"settlements": [batch_summary(row) for row in rows]},
    )
