import httpx
import pytest

from courtpay_mcp import main
from tests.conftest import ACTOR, EXPENSE, OTHER, ROOT

pytestmark = pytest.mark.usefixtures("actor")

EVENT = "88888888-8888-4888-8888-888888888888"
TEMPLATE = "99999999-9999-4999-8999-999999999999"


async def test_event_conversion_maps_named_voters_and_uses_expense_status(resolve, expect):
    resolve("An", ACTOR)
    resolve("Binh", OTHER)
    expect(
        "POST", f"{ROOT}/events/{EVENT}/convert",
        {"cash_out_id": EXPENSE, "event": {
            "id": EVENT, "title": "Lunch", "status": "converted",
            "votes": [{"vote_kind": "yes"}, {"vote_kind": "no"}, {"vote_kind": "yes"}],
        }},
        body={
            "paid_by_member_id": ACTOR, "category": "food", "total_amount": 5000,
            "split_type": "percentage", "title": None, "notes": None,
            "percentages": {ACTOR: 40, OTHER: 60},
        },
    )
    expense = {"category": "food", "total_amount": 5000, "title": "Lunch", "status": "pending"}
    expect("GET", f"{ROOT}/cash-outs/{EXPENSE}", expense)
    result = await main.event_convert(
        EVENT, "An", "food", 5000, "percentage", percentages={ACTOR: 40, "Binh": 60},
    )
    assert result["data"] == {**expense, "cash_out_id": EXPENSE, "event_id": EVENT, "voter_count": 2}


async def test_event_rejects_invalid_filter_before_http():
    result = await main.list_events(status_filter="unknown")
    assert result["success"] is False
    assert "status_filter" in result["message"]


async def test_share_token_minted_only_when_not_yet_issued(expect):
    path = f"{ROOT}/share-token"
    expect("GET", path, {"share_token": None})
    expect("POST", f"{path}/rotate", {"share_token": "token"})
    minted = await main.get_or_create_share_token()
    assert minted["data"] == {"share_token": "token", "rotated": True}
    expect("GET", path, {"share_token": "token"})
    existing = await main.get_or_create_share_token()
    assert existing["data"] == {"share_token": "token", "rotated": False}


async def test_default_recurring_participants_exclude_payer_and_archived_members(resolve, expect):
    resolve("An", ACTOR)
    expect(
        "GET", f"{ROOT}/members",
        [{"id": ACTOR}, {"id": OTHER}, {"id": "old", "archived_at": "2026-01-01"}],
        params={"page": 1, "page_size": 100},
    )
    template = {"id": TEMPLATE, "title": "Rent", "total_amount": 9000, "cron_pattern": "0 8 1 * *"}
    expect(
        "POST", f"{ROOT}/recurring", template,
        body={
            "paid_by": ACTOR, "title": "Rent", "category": "other", "discount_amount": 1000,
            "cron_pattern": "0 8 1 * *", "line_items": [{
                "description": "Rent", "unit_price": 10000, "quantity": 1,
                "participant_ids": [OTHER], "split_type": "equal",
            }],
        },
    )
    result = await main.create_recurring(
        "An", "An", "Rent", "other", 9000, "0 8 1 * *", discount_amount=1000,
    )
    assert result["data"] == {**template, "paid_by_name": "An"}


async def test_execute_recurring_keeps_committed_id_if_detail_read_fails(expect):
    next_run = "2026-12-01T08:00:00Z"
    expect(
        "POST", f"{ROOT}/recurring/{TEMPLATE}/execute",
        {"cash_out_id": EXPENSE, "recurring_id": TEMPLATE, "next_run": next_run},
    )
    expect("GET", f"{ROOT}/cash-outs/{EXPENSE}", httpx.Response(502, text="Bad gateway"))
    result = await main.execute_recurring(TEMPLATE)
    assert result["success"] is True
    assert result["data"] == {"cash_out_id": EXPENSE, "source_recurring_id": TEMPLATE, "next_run": next_run}
    assert "Bad gateway" in result["message"]
