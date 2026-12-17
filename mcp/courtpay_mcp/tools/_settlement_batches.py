"""Visibility and response mapping for the settlement API."""

from typing import Any

from courtpay_mcp import backend
from courtpay_mcp.tenant_context import get_member_id


async def read_batches(tenant_id: str, path: str, *, status: str | None = None) -> Any:
    """Read the tenant list or detail for staff, participant scope otherwise.

    Even staff get participant-only visibility by default. Request the wider
    view explicitly and let the API decide whether to grant it.
    """
    actor = get_member_id()
    params = {"status": status} if status else {}
    try:
        return await backend.request(
            "GET",
            path,
            params={**params, "scope": "tenant"},
            tenant_id=tenant_id,
            member_id=actor,
        )
    except backend.BackendError as exc:
        if exc.status_code != 403:
            raise
    return await backend.request(
        "GET", path, params=params, tenant_id=tenant_id, member_id=actor
    )


def batch_summary(batch: dict) -> dict:
    """Keep the list projection small; paid batches no longer have a balance."""
    amount = batch["total_amount"]
    if batch["status"] == "paid" and not amount:
        amount = batch["paid_amount"]
    return {
        "id": batch["id"],
        "from_member_name": batch["from_member_name"] or "Unknown",
        "to_member_name": batch["to_member_name"] or "Unknown",
        "total_amount": amount,
        "transfer_count": batch["transfer_count"],
        "status": batch["status"],
        "created_at": batch.get("created_at"),
        "paid_at": batch.get("paid_at"),
    }


def qr_batch(response: dict) -> dict:
    """Flatten SettlementQrResponse without exposing debtor contact details."""
    batch = response["batch"]
    bank = response.get("bank_details") or {}
    return {
        "batch_id": batch["id"],
        "from_member_id": batch["from_member_id"],
        "to_member_id": batch["to_member_id"],
        "from_member_name": batch["from_member_name"] or "Unknown",
        "to_member_name": batch["to_member_name"] or "Unknown",
        "total_amount": batch["total_amount"],
        "transfer_count": batch["transfer_count"],
        "status": batch["status"],
        "transfer_content": response["transfer_content"],
        "bank_name": bank.get("bank_name"),
        "bank_bin": bank.get("bank_bin"),
        "bank_account_number": bank.get("bank_account_number"),
        "bank_account_name": bank.get("bank_account_name"),
        "qr_payload": response["qr_payload"],
    }
