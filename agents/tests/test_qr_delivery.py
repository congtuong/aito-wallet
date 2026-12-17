"""Tests for Telegram QR delivery parsing/captions."""
import pytest

from courtpay_agents.telegram_bot.qr_delivery import (
    extract_qr_items,
    format_qr_caption,
)


def _transfer_data() -> dict:
    return {
        "transfer_id": "t1",
        "amount": 50000,
        "remaining_amount": 50000,
        "description": "Tiền sân tháng 4",
        "transfer_content": "BMabc",
        "from_member_name": "Alice",
        "to_member_name": "Bob",
        "bank_name": "Vietcombank",
        "bank_bin": "970436",
        "bank_account_number": "123",
        "bank_account_name": "BOB",
        "qr_payload": "EMV-TRANSFER",
    }


def _settlement_data(batch_id: str = "b1", to_name: str = "Bob") -> dict:
    return {
        "batch_id": batch_id,
        "total_amount": 80000,
        "transfer_count": 2,
        "transfer_content": "STLabc",
        "from_member_name": "Alice",
        "to_member_name": to_name,
        "bank_name": "Vietcombank",
        "bank_bin": "970436",
        "bank_account_number": "123",
        "bank_account_name": "BOB",
        "qr_payload": f"EMV-{batch_id}",
    }


def test_extracts_transfer_qr_from_mcp_envelope():
    items = extract_qr_items(
        "generate_bank_transfer_qr",
        {"success": True, "message": "ok", "data": _transfer_data()},
    )

    assert len(items) == 1
    item = items[0]
    assert item["kind"] == "transfer"
    assert item["to_name"] == "Bob"
    assert item["amount"] == 50000
    assert item["description"] == "Tiền sân tháng 4"


def test_extracts_single_settlement_qr():
    items = extract_qr_items(
        "settle_all_debts",
        {"success": True, "data": _settlement_data()},
    )

    assert len(items) == 1
    assert items[0]["kind"] == "settlement"
    assert items[0]["transfer_count"] == 2


def test_extracts_single_settlement_qr_for_incoming_debtor_tool():
    items = extract_qr_items(
        "settle_all_debts_from_debtor",
        {"success": True, "data": _settlement_data()},
    )

    assert len(items) == 1
    assert items[0]["kind"] == "settlement"
    assert items[0]["id"] == "b1"
    assert items[0]["amount"] == 80000


def test_extracts_bulk_settlement_qrs():
    items = extract_qr_items(
        "bulk_create_net_settlements",
        {
            "success": True,
            "data": {
                "batches": [
                    _settlement_data("b1", "Bob"),
                    _settlement_data("b2", "Alice"),
                ]
            },
        },
    )

    assert [i["id"] for i in items] == ["b1", "b2"]
    assert [i["to_name"] for i in items] == ["Bob", "Alice"]


def test_unwraps_json_string_result():
    import json

    items = extract_qr_items(
        "settle_all_debts",
        {"result": json.dumps({"success": True, "data": _settlement_data()})},
    )

    assert len(items) == 1


def test_ignores_error_or_malformed_results():
    assert extract_qr_items("settle_all_debts", {"success": False, "message": "no"}) == []
    assert extract_qr_items("settle_all_debts", "not json") == []
    assert extract_qr_items("generate_bank_transfer_qr", {"data": {"qr_payload": ""}}) == []


def test_caption_names_receiver_amount_and_escapes_html():
    item = extract_qr_items(
        "generate_bank_transfer_qr",
        {"success": True, "data": {**_transfer_data(), "to_member_name": "<Bob>"}},
    )[0]

    caption = format_qr_caption(item)
    assert "Mã QR chuyển khoản" in caption
    assert "&lt;Bob&gt;" in caption
    assert "50,000 VND" in caption
    assert "Tiền sân tháng 4" in caption
    assert "Nội dung CK" in caption


def test_settlement_caption_includes_debt_count():
    item = extract_qr_items(
        "settle_all_debts",
        {"success": True, "data": _settlement_data()},
    )[0]

    caption = format_qr_caption(item)
    assert "Mã QR tất toán" in caption
    assert "2 khoản nợ" in caption


def test_telegram_agent_tools_do_not_expose_a_second_qr_sender(monkeypatch):
    """QR delivery belongs to the transport; the model has no duplicate sender."""
    from courtpay_agents.config import settings
    from courtpay_agents.telegram_bot.agent_tools import build_telegram_tools

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "test-token")

    tools = build_telegram_tools("42")
    exposed = {
        getattr(fn, "__name__", "")
        for toolkit in tools
        for fn in getattr(toolkit, "tools", [])
    }

    assert "send_message" in exposed
    assert "send_bank_qr" not in exposed


@pytest.mark.asyncio
async def test_send_qr_photos_posts_one_photo_per_item():
    """The agent path delivers one PNG photo per QR item to the chat."""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from courtpay_agents.telegram_bot.agent_run import _send_qr_photos

    items = extract_qr_items(
        "bulk_create_net_settlements",
        {
            "success": True,
            "data": {
                "batches": [
                    _settlement_data("b1", "Bob"),
                    _settlement_data("b2", "Alice"),
                ]
            },
        },
    )

    bot = SimpleNamespace(send_photo=AsyncMock())
    context = SimpleNamespace(bot=bot)
    update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=42),
        message=SimpleNamespace(chat_id=42),
    )

    await _send_qr_photos(update, context, items)

    assert bot.send_photo.await_count == 2
    first = bot.send_photo.await_args_list[0].kwargs
    assert first["chat_id"] == 42
    assert "Mã QR tất toán" in first["caption"]
    assert first["parse_mode"] == "HTML"
