import httpx
import pytest

from courtpay_mcp import main
from tests.conftest import ACTOR, OTHER, ROOT, TENANT

pytestmark = pytest.mark.usefixtures("actor")

BATCH = "55555555-5555-4555-8555-555555555555"
PAYMENT = "66666666-6666-4666-8666-666666666666"
TRANSFER = "77777777-7777-4777-8777-777777777777"


@pytest.mark.parametrize(
    ("tool", "action", "status"),
    [
        (main.request_payment_review, "request-review", "pending"),
        (main.approve_payment_review, "approve", "approved"),
        (main.reject_payment_review, "reject", "rejected"),
    ],
)
async def test_payment_review_transitions(expect, tool, action, status):
    expect("POST", f"{ROOT}/payments/{PAYMENT}/{action}", {
        "id": PAYMENT, "status": status, "amount": 5000, "private_note": "internal",
    })
    result = await tool(PAYMENT)
    assert result["success"] is True
    assert result["data"] == {"id": PAYMENT, "status": status, "amount": 5000}


async def test_bank_qr_preserves_backend_remaining_amount_and_payload(expect):
    qr = {
        "transfer_id": TRANSFER, "amount": 7000, "paid_amount": 2000, "remaining_amount": 5000,
        "description": "Tea", "transfer_content": "CP-123", "status": "partially_paid",
        "from_member_name": "An", "to_member_name": "Binh", "bank_name": "Bank",
        "bank_bin": "970000", "bank_account_number": "0001", "bank_account_name": "BINH",
        "qr_payload": "bank-qr-payload",
    }
    expect(
        "POST", f"{ROOT}/payments/bank-transfer-requests", {**qr, "internal_token": "private"},
        body={"transfer_id": TRANSFER},
    )
    result = await main.generate_bank_transfer_qr(TRANSFER)
    assert result["data"] == qr


async def test_transfer_resolves_parties_without_forwarding_creator(resolve, expect):
    resolve("An", ACTOR)
    resolve("Binh", OTHER)
    expect(
        "POST", f"/api/transfers/{TENANT}",
        {"id": TRANSFER, "status": "pending", "amount": 5000, "description": "Tea"},
        body={"from_member_id": ACTOR, "to_member_id": OTHER, "amount": 5000, "description": "Tea"},
    )
    result = await main.create_transfer("An", "Binh", 5000, description="Tea")
    assert result["data"] == {
        "transfer_id": TRANSFER, "from_name": "An", "to_name": "Binh",
        "amount": 5000, "description": "Tea", "status": "pending",
    }


async def test_transfer_cannot_forge_creator(resolve):
    resolve("An", ACTOR)
    resolve("Binh", OTHER)
    resolve("Binh", OTHER)
    result = await main.create_transfer("An", "Binh", 5000, created_by_name="Binh")
    assert result == {
        "success": False, "message": "Transfer creator must be the authenticated member.", "data": None,
    }


async def test_settlement_falls_back_to_participant_scope_then_confirms_only_balance(expect):
    path = f"{ROOT}/settlements/{BATCH}"
    expect("GET", path, httpx.Response(403, text="Staff only"), params={"scope": "tenant"})
    expect("GET", path, {"batch": {
        "id": BATCH, "status": "pending", "remaining_amount": 1500,
        "total_amount": 5000, "transfer_count": 2,
    }})
    expect(
        "POST", f"{path}/confirm", {"id": BATCH, "status": "paid", "transfer_count": 0},
        body={"paid_amount": 1500},
    )
    result = await main.confirm_settlement(BATCH)
    assert result["data"] == {
        "batch_id": BATCH, "status": "paid", "total_amount": 1500, "completed_count": 2,
    }


async def test_paid_settlement_does_not_charge_again(expect):
    expect(
        "GET", f"{ROOT}/settlements/{BATCH}", {"batch": {"id": BATCH, "status": "paid"}},
        params={"scope": "tenant"},
    )
    result = await main.confirm_settlement(BATCH)
    assert result["data"] == {"batch_id": BATCH, "status": "paid"}


async def test_debts_owed_to_me_reads_owed_by_as_debtors(expect):
    pairs = {
        "owed": [
            {"to_member_id": OTHER, "to_member_name": "Other", "remaining_amount": 5000, "transfer_count": 1},
        ],
        "owed_by": [
            {"to_member_id": OTHER, "to_member_name": "Thuan", "remaining_amount": 130549, "transfer_count": 2},
        ],
    }
    expect("GET", f"{ROOT}/settlements/all-pairs", pairs)
    result = await main.get_debts_owed_to_me()
    assert result["data"] == {
        "total_remaining": 130549,
        "debtors": [{
            "from_member_id": OTHER, "from_member_name": "Thuan",
            "remaining_amount": 130549, "transfer_count": 2,
        }],
    }


async def test_settle_all_debts_from_debtor_creates_one_batch_qr(expect, resolve):
    resolve("Thuan", OTHER)
    batch = {
        "id": BATCH, "from_member_id": OTHER, "to_member_id": ACTOR,
        "from_member_name": "Thuan", "to_member_name": "An",
        "total_amount": 130549, "transfer_count": 3, "status": "pending",
    }
    expect(
        "POST", f"{ROOT}/settlements",
        {
            "batch": batch,
            "transfer_content": "BM-batch",
            "qr_payload": "EMV-BATCH",
            "bank_details": {
                "bank_name": "MBBank", "bank_bin": "970422",
                "bank_account_number": "0346577886", "bank_account_name": "AN",
            },
        },
        body={"from_member_id": OTHER, "to_member_id": ACTOR},
    )
    result = await main.settle_all_debts_from_debtor("Thuan")
    assert result["success"] is True
    assert result["data"] == {
        "batch_id": BATCH, "from_member_id": OTHER, "to_member_id": ACTOR,
        "from_member_name": "Thuan", "to_member_name": "An",
        "total_amount": 130549, "transfer_count": 3, "status": "pending",
        "transfer_content": "BM-batch", "bank_name": "MBBank", "bank_bin": "970422",
        "bank_account_number": "0346577886", "bank_account_name": "AN",
        "qr_payload": "EMV-BATCH",
    }


async def test_simplified_debts_use_net_not_gross_amounts(expect):
    pairs = [{"net_amount": 3000, "gross_amount": 7000}, {"net_amount": 900, "gross_amount": 1200}]
    expect("GET", f"{ROOT}/settlements/simplified", pairs)
    result = await main.get_pairwise_debts()
    assert result["data"] == {
        "definition": "pairwise_net_open_transfers", "total_amount": 3900, "pairs": pairs,
    }
