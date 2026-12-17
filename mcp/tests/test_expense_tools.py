import httpx
import pytest

from courtpay_mcp import main
from tests.conftest import ACTOR, EXPENSE, OTHER, ROOT, TENANT

pytestmark = pytest.mark.usefixtures("actor")

CASH_OUTS = f"{ROOT}/cash-outs"


async def test_create_expense_forwards_invoice_discount_and_aggregates_backend_splits(
    resolve, expect
):
    resolve("An", ACTOR)
    resolve("Binh", OTHER)
    expect(
        "POST", CASH_OUTS,
        {
            "id": EXPENSE, "paid_by": OTHER, "title": "Lunch", "category": "food",
            "total_amount": 8999, "discount_amount": 1501, "status": "pending",
            "line_items": [
                {"splits": [{"member_id": ACTOR, "share_amount": 2499}]},
                {"splits": [
                    {"member_id": ACTOR, "share_amount": 3500},
                    {"member_id": OTHER, "share_amount": 3000},
                ]},
            ],
        },
        body={
            "paid_by": OTHER, "title": "Lunch", "category": "food", "notes": None,
            "discount_amount": 1501, "total_amount": 8999,
            "line_items": [
                {"description": "Tea", "quantity": 1, "unit_price": 3500,
                 "discount_amount": 0, "participant_ids": [ACTOR], "split_type": "equal"},
                {"description": "Rice", "quantity": 2, "unit_price": 3500,
                 "discount_amount": 0, "participant_ids": [ACTOR, OTHER], "split_type": "equal"},
            ],
        },
    )
    result = await main.create_expense(
        "An", "Binh", "Lunch", "food", 8999, "equal", ["An", "Binh"],
        discount_amount=1501,
        line_items=[
            {"description": "Tea", "unit_price": 3500, "participant_names": ["An"]},
            {"description": "Rice", "quantity": 2, "unit_price": 3500},
        ],
    )
    assert result["success"] is True
    assert result["data"]["cash_out_id"] == EXPENSE
    assert result["data"]["paid_by_name"] == "Binh"
    assert result["data"]["shares"] == [
        {"member_id": ACTOR, "name": "An", "amount": 5999},
        {"member_id": OTHER, "name": "Binh", "amount": 3000},
    ]


async def test_vat_row_is_rejected_before_write():
    result = await main.create_expense(
        "An", "An", "Lunch", "food", 6000, "equal", ["An"],
        line_items=[{"description": "VAT", "unit_price": 5000}],
    )
    assert result["success"] is False
    assert "tax row" in result["message"]


async def test_discounted_custom_split_is_validated_by_backend(resolve, expect):
    resolve("An", ACTOR)
    expect(
        "POST", CASH_OUTS,
        httpx.Response(
            400,
            json={
                "detail": "Custom split amounts must sum to total: "
                "expected 10000, got 9000"
            },
        ),
        body={
            "paid_by": ACTOR, "title": "Lunch", "category": "food", "notes": None,
            "discount_amount": 1000, "total_amount": 9000,
            "line_items": [{
                "description": "Lunch", "quantity": 1, "unit_price": 10000,
                "discount_amount": 0, "participant_ids": [ACTOR],
                "split_type": "custom", "custom_amounts": {ACTOR: 9000},
            }],
        },
    )
    result = await main.create_expense(
        "An", "An", "Lunch", "food", 9000, "custom", ["An"],
        custom_splits={"An": 9000}, discount_amount=1000,
    )
    assert result["success"] is False
    assert "Custom split amounts must sum to total" in result["message"]


async def test_confirmed_total_mismatch_is_rejected_by_backend(resolve, expect):
    resolve("An", ACTOR)
    expect(
        "POST", CASH_OUTS,
        httpx.Response(
            400,
            json={
                "detail": "line_items minus discount_amount add up to 5,000 VND "
                "but total_amount is 6,000 VND."
            },
        ),
        body={
            "paid_by": ACTOR, "title": "Lunch", "category": "food", "notes": None,
            "discount_amount": 0, "total_amount": 6000,
            "line_items": [
                {"description": "Tea", "quantity": 1, "unit_price": 5000,
                 "discount_amount": 0, "participant_ids": [ACTOR], "split_type": "equal"},
            ],
        },
    )
    result = await main.create_expense(
        "An", "An", "Lunch", "food", 6000, "equal", ["An"],
        line_items=[{"description": "Tea", "unit_price": 5000}],
    )
    assert result["success"] is False
    assert "total_amount" in result["message"]


async def test_different_identifiers_for_same_participant_cannot_double_charge(resolve):
    resolve("An", ACTOR)
    resolve(ACTOR, ACTOR)
    result = await main.create_expense("An", "An", "Tea", "food", 5000, "equal", ["An", ACTOR])
    assert result["success"] is False
    assert "more than once" in result["message"]


async def test_preview_translates_custom_splits_and_never_creates(resolve, expect):
    resolve("An", ACTOR)
    resolve("Binh", OTHER)
    expect(
        "POST", f"{CASH_OUTS}/validate",
        {
            "valid": True, "computed_total": 5000, "errors": [],
            "line_items": [{"shares": [
                {"member_id": ACTOR, "share_amount": 1000},
                {"member_id": OTHER, "share_amount": 4000},
            ]}],
        },
        body={
            "paid_by": ACTOR, "title": "Tea", "category": "food", "notes": None,
            "discount_amount": 0, "total_amount": 5000,
            "line_items": [{
                "description": "Tea", "quantity": 1, "unit_price": 5000, "discount_amount": 0,
                "participant_ids": [ACTOR, OTHER], "split_type": "custom",
                "custom_amounts": {ACTOR: 1000, OTHER: 4000},
            }],
        },
    )
    result = await main.validate_cash_out(
        "An", "An", "food", "custom", ["An", "Binh"], title="Tea", total_amount=5000,
        custom_splits={"An": 1000, "Binh": 4000},
    )
    assert result["ok"] is True
    assert result["shares"] == [{"name": "An", "amount": 1000}, {"name": "Binh", "amount": 4000}]
    assert result["normalized_draft"]["participant_names"] == ["An", "Binh"]


async def test_validate_receipt_discount_uses_backend_shares(resolve, expect):
    resolve("An", ACTOR)
    resolve("Binh", OTHER)
    expect(
        "POST", f"{CASH_OUTS}/validate",
        {
            "valid": True, "computed_total": 8999, "errors": [],
            "line_items": [
                {
                    "description": "Tea", "quantity": 1, "unit_price": 3500,
                    "discount_amount": 0, "amount": 3500, "split_type": "equal",
                    "shares": [{"member_id": ACTOR, "share_amount": 2499}],
                },
                {
                    "description": "Rice", "quantity": 2, "unit_price": 3500,
                    "discount_amount": 0, "amount": 7000, "split_type": "equal",
                    "shares": [
                        {"member_id": ACTOR, "share_amount": 3500},
                        {"member_id": OTHER, "share_amount": 3000},
                    ],
                },
            ],
        },
        body={
            "paid_by": ACTOR, "title": "Lunch", "category": "food", "notes": None,
            "discount_amount": 1501, "total_amount": 8999,
            "line_items": [
                {"description": "Tea", "quantity": 1, "unit_price": 3500,
                 "discount_amount": 0, "participant_ids": [ACTOR], "split_type": "equal"},
                {"description": "Rice", "quantity": 2, "unit_price": 3500,
                 "discount_amount": 0, "participant_ids": [ACTOR, OTHER], "split_type": "equal"},
            ],
        },
    )
    result = await main.validate_cash_out(
        "An", "An", "food", "equal", ["An", "Binh"], title="Lunch",
        total_amount=8999, discount_amount=1501,
        line_items=[
            {"description": "Tea", "unit_price": 3500, "participant_names": ["An"]},
            {"description": "Rice", "quantity": 2, "unit_price": 3500},
        ],
    )
    assert result["ok"] is True
    assert result["computed_total"] == 8999
    assert result["shares"] == [
        {"name": "An", "amount": 5999},
        {"name": "Binh", "amount": 3000},
    ]
    assert result["line_item_shares"][0]["shares"] == [{"name": "An", "amount": 2499}]
    assert result["line_item_shares"][1]["shares"] == [
        {"name": "An", "amount": 3500},
        {"name": "Binh", "amount": 3000},
    ]


async def test_missing_member_preview_keeps_confirmed_total_without_partial_shares(resolve, expect):
    resolve("An", ACTOR)
    expect("GET", f"{ROOT}/members/resolve", httpx.Response(404, text="Unknown"), params={"name": "Binh"})
    result = await main.validate_cash_out(
        "An", "An", "food", participant_names=["An", "Binh"],
        total_amount=7500,
        line_items=[{"description": "Tea", "unit_price": 4000, "quantity": 2, "discount_amount": 500}],
    )
    assert result["ok"] is False
    assert result["missing_members"] == ["Binh"]
    assert result["computed_total"] == 7500
    assert result["shares"] == result["line_item_shares"] == []


async def test_committed_close_stays_successful_if_transfer_read_fails(expect):
    expect("POST", f"{CASH_OUTS}/{EXPENSE}/close", {"id": EXPENSE, "status": "closed"})
    expect(
        "GET", f"/api/transfers/{TENANT}", httpx.Response(503, text="Unavailable"),
        params={"cash_out_id": EXPENSE, "exclude_status": "cancelled", "page": 1, "page_size": 100},
    )
    result = await main.close_expense(EXPENSE)
    assert result["success"] is True
    assert result["data"] == {"cash_out_id": EXPENSE, "status": "closed", "transfers": None}
    assert "Unavailable" in result["message"]
