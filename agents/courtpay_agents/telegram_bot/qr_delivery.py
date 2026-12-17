"""Extract QR payloads from agent tool results and format Telegram captions.

The web copilot renders QR tool results as cards. Telegram has no such
renderer, so the agent path has to turn the same tool payloads into a PNG
photo with a caption.

This module is pure: parsing + caption text. Sending lives in
``agent_run``.
"""

from __future__ import annotations

import html
import json
from typing import Any


def _decode(value: Any) -> Any:
    """Decode a JSON string; return the value unchanged otherwise."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return None
    return value


def _unwrap(result: Any) -> dict | None:
    """Unwrap ``{result: ...}`` / ``{success, data}`` into the data dict."""
    value = _decode(result)
    if not isinstance(value, dict):
        return None

    if "result" in value:
        inner = _decode(value["result"])
        if isinstance(inner, dict):
            value = inner

    data = _decode(value.get("data"))
    if isinstance(data, dict):
        return data
    if "qr_payload" in value:
        return value
    return None


def _item(
    kind: str,
    raw: dict,
    *,
    id_key: str,
    amount_key: str,
) -> dict | None:
    """Normalise one QR-bearing tool payload into a delivery item."""
    qr_payload = raw.get("qr_payload")
    if not isinstance(qr_payload, str) or not qr_payload:
        return None

    return {
        "kind": kind,
        "id": str(raw.get(id_key) or ""),
        "to_name": raw.get("to_member_name"),
        "from_name": raw.get("from_member_name"),
        "amount": raw.get(amount_key) or raw.get("amount") or 0,
        "description": raw.get("description"),
        "transfer_content": raw.get("transfer_content"),
        "transfer_count": raw.get("transfer_count") or 1,
        "bank_name": raw.get("bank_name"),
        "bank_bin": raw.get("bank_bin") or "",
        "bank_account_number": raw.get("bank_account_number") or "",
        "bank_account_name": raw.get("bank_account_name") or "",
        "qr_payload": qr_payload,
    }


def extract_qr_items(tool_name: str, result: Any) -> list[dict]:
    """The QR items carried by one tool result (empty when there is none)."""
    data = _unwrap(result)
    if data is None:
        return []

    if tool_name == "bulk_create_net_settlements" or isinstance(
        data.get("batches"), list
    ):
        items: list[dict] = []
        for raw in data.get("batches") or []:
            if not isinstance(raw, dict):
                continue
            item = _item(
                "settlement", raw, id_key="batch_id", amount_key="total_amount"
            )
            if item is not None:
                items.append(item)
        return items

    if tool_name in ("settle_all_debts", "settle_all_debts_from_debtor") or "batch_id" in data:
        item = _item(
            "settlement", data, id_key="batch_id", amount_key="total_amount"
        )
        return [item] if item is not None else []

    if tool_name == "generate_bank_transfer_qr" or "transfer_id" in data:
        item = _item(
            "transfer", data, id_key="transfer_id", amount_key="remaining_amount"
        )
        return [item] if item is not None else []

    return []


def _format_vnd(amount: Any) -> str:
    """Format a VND amount for a Telegram caption."""
    try:
        return f"{int(amount):,} VND"
    except (TypeError, ValueError):
        return "0 VND"


def format_qr_caption(item: dict) -> str:
    """The HTML caption shown under the QR photo (max 1024 chars)."""
    kind = item.get("kind")
    to_name = html.escape(str(item.get("to_name") or "người nhận"))
    amount = _format_vnd(item.get("amount"))
    bank = html.escape(str(item.get("bank_name") or item.get("bank_bin") or ""))
    account = html.escape(str(item.get("bank_account_number") or ""))
    account_name = html.escape(str(item.get("bank_account_name") or ""))
    content = html.escape(str(item.get("transfer_content") or ""))

    title = "Mã QR tất toán" if kind == "settlement" else "Mã QR chuyển khoản"
    lines = [
        f"✅ <b>{title}</b>",
        "",
        f"<b>Người nhận:</b> {to_name}",
        f"<b>Số tiền:</b> <code>{amount}</code>",
    ]

    if kind == "settlement":
        lines.append(f"<b>Gồm:</b> {item.get('transfer_count') or 1} khoản nợ")

    description = item.get("description")
    if description:
        lines.append(f"<b>Mô tả:</b> {html.escape(str(description))}")

    if bank:
        lines.append(f"<b>Ngân hàng:</b> {bank}")
    if account:
        lines.append(f"<b>STK:</b> <code>{account}</code>")
    if account_name:
        lines.append(f"<b>Chủ TK:</b> {account_name}")
    if content:
        lines.append(f"<b>Nội dung CK:</b> <code>{content}</code>")

    return "\n".join(lines)[:1024]
