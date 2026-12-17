import httpx
import pytest

from courtpay_mcp import main
from tests.conftest import ACTOR, EXPENSE, OTHER, ROOT, TENANT

pytestmark = pytest.mark.usefixtures("actor")


async def test_member_search_omits_archived_and_sensitive_fields(expect):
    members = [
        {"id": ACTOR, "name": "An", "balance": -3000, "role": "admin", "pin": "1234"},
        {"id": OTHER, "name": "Anh", "archived_at": "2026-11-01"},
    ]
    expect(
        "GET", f"{ROOT}/members", {"total": 2, "items": members},
        params={"q": "An", "page": 1, "page_size": 100},
    )
    result = await main.list_members(search="An")
    assert result["success"] is True
    assert result["data"]["members"] == [{
        "id": ACTOR, "name": "An", "phone": None, "email": None, "balance": -3000, "role": "admin",
    }]


async def test_member_update_sends_only_supplied_fields(resolve, expect):
    resolve("Binh", OTHER)
    expect(
        "PATCH", f"{ROOT}/members/{OTHER}", {"id": OTHER, "name": "Binh", "role": "admin"},
        body={"role": "admin"},
    )
    result = await main.update_member(" Binh ", role="admin")
    assert result["data"] == {"id": OTHER, "name": "Binh", "role": "admin"}


async def test_add_note_uses_authenticated_author(resolve, expect):
    resolve("An", ACTOR)
    note = {
        "id": "n1", "author_name": "An", "cash_out_id": EXPENSE,
        "content": "Court 3", "created_at": "2026-10-01T03:00:00Z",
    }
    expect("POST", f"{ROOT}/cash-outs/{EXPENSE}/notes", note, body={"content": "Court 3"})
    result = await main.add_note(EXPENSE, "An", "Court 3")
    assert result["data"] == {**note, "attachment_url": None}


async def test_note_impersonation_rejected_before_write(resolve):
    resolve("Binh", OTHER)
    result = await main.add_note(EXPENSE, "Binh", "Not my note")
    assert result == {
        "success": False, "data": None,
        "message": "Access denied: you can only add notes as yourself.",
    }


async def test_notes_reverse_across_page_boundaries(expect):
    path = f"{ROOT}/cash-outs/{EXPENSE}/notes"
    for page, day in [(1, "02"), (2, "01")]:
        note = {"id": day, "author_name": None, "content": "Tea", "created_at": f"2026-11-{day}"}
        expect("GET", path, {"pages": 2, "items": [note]}, params={"page": page, "page_size": 100})
    result = await main.list_notes(EXPENSE)
    assert [(n["id"], n["author_name"]) for n in result["data"]["notes"]] == [
        ("01", "Unknown"), ("02", "Unknown"),
    ]


async def test_report_distinguishes_pending_and_unsettled_amounts(expect):
    expect("GET", f"{ROOT}/reports/summary", {
        "total_payments": 5000, "total_cash_outs": 4000, "total_transfers": 3000,
        "pending_cash_outs_count": 1, "pending_cash_outs_amount": 1000,
        "cash_outs_unsettled_count": 2, "cash_outs_unsettled_amount": 2500,
        "by_category": {"food": 4000},
    })
    result = await main.get_summary()
    assert result["data"] == {
        "total_topups": 5000, "total_cash_outs": 4000, "total_transfers": 3000,
        "pending_cash_outs_count": 1, "pending_cash_outs_amount": 1000,
        "unsettled_cash_outs_count": 2, "total_unsettled_amount": 2500,
        "cash_outs_unsettled_count": 2, "total_cash_outs_unsettled": 2500,
        "categories": {"food": 4000},
    }


async def test_activity_resolves_actor_caps_limit_and_translates_filters(resolve, expect):
    resolve("Binh", OTHER)
    entry = {
        "id": "a1", "member_name": "Binh", "action": "create", "entity_type": "cash_out",
        "entity_id": EXPENSE, "created_at": "2026-11-01T02:00:00Z",
    }
    expect(
        "GET", f"/api/activity/{TENANT}", {"items": [entry]},
        params={"actor": OTHER, "page_size": 100, "event": "create", "entity_type": "cash_out"},
    )
    result = await main.get_activity_log("Binh", limit=130, action="create", entity_type="cash_out")
    assert result["data"]["activities"] == [{**entry, "actor_name": "Binh", "changes": None}]


async def test_notification_actions_and_unread_filter(expect):
    row = {"id": "n1", "title": "Vote", "type": "cash_out_approval", "is_read": False}
    actions = [{"action": "approve", "cash_out_id": EXPENSE}]
    expect(
        "GET", f"/api/notifications/{TENANT}",
        {"items": [{**row, "notif_metadata": {"actions": actions, "private": "internal"}}]},
        params={"page": 1, "page_size": 100, "type": "cash_out_approval", "unread_only": True},
    )
    result = await main.list_notifications(unread_only=True, type="cash_out_approval")
    assert result["data"]["notifications"] == [{**row, "message": None, "actions": actions}]


async def test_backend_rejection_is_returned_to_the_model(expect):
    error = {"code": "forbidden", "message": "Only an owner can add members."}
    expect(
        "POST", f"{ROOT}/members", httpx.Response(403, json={"ok": False, "error": error}),
        body={"name": "Binh", "email": "binh@example.org"},
    )
    result = await main.add_member("Binh", email="binh@example.org")
    assert result == {"success": False, "message": error["message"], "data": None}
