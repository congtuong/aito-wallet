import json

import httpx
import pytest

from courtpay_mcp import main
from tests.conftest import ACTOR, ROOT

EXPECTED_TOOLS = set("""
    get_activity_log
    create_event list_events event_vote event_close_voting event_convert get_or_create_share_token
    create_expense create_multi_line_expense validate_cash_out list_expenses close_expense
    approve_expense reject_expense update_expense_payer get_expense_detail update_expense
    cancel_expense reopen_expense delete_expense
    list_members get_balance add_member update_member remove_member
    list_notes add_note delete_note
    list_notifications mark_notification_read mark_all_notifications_read
    generate_bank_transfer_qr request_payment_review approve_payment_review reject_payment_review
    list_recurring create_recurring update_recurring toggle_recurring delete_recurring execute_recurring
    get_summary get_monthly_report
    get_my_debts_by_creditor get_debts_owed_to_me settle_all_debts settle_all_debts_from_debtor
    confirm_settlement cancel_settlement list_settlements get_pairwise_debts bulk_create_net_settlements
    create_transfer update_transfer list_transfers delete_transfer get_open_transfers_by_status
""".split())


@pytest.fixture
async def client():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://127.0.0.1:8002"
    ) as client:
        yield client


async def test_public_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "badminton-mcp"}


@pytest.mark.parametrize("auth", [{}, {"X-MCP-API-Key": "wrong"}])
async def test_unauthenticated_request_stops_before_session(client, auth):
    response = await client.post("/mcp", headers=auth, json={})
    assert response.status_code == 401
    assert response.json() == {"error": "Unauthorized"}


async def test_streamable_catalogue_and_scoped_tool_calls(client, headers, expect):
    client.headers.update(headers)
    client.headers["Accept"] = "application/json, text/event-stream"

    async def rpc(request_id, method, params):
        response = await client.post(
            "/mcp", json={"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        )
        assert response.status_code == 200, response.text
        message = response.json()
        assert message["id"] == request_id and "result" in message, message
        if method == "initialize":
            client.headers["Mcp-Session-Id"] = response.headers["Mcp-Session-Id"]
            client.headers["MCP-Protocol-Version"] = message["result"]["protocolVersion"]
        return message["result"]

    async with main.app.router.lifespan_context(main.app):
        info = await rpc(1, "initialize", {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "1"},
        })
        assert info["serverInfo"]["name"] == "badminton-tools"
        ready = await client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"})
        assert ready.status_code == 202

        tools = (await rpc(2, "tools/list", {}))["tools"]
        assert {tool["name"] for tool in tools} == EXPECTED_TOOLS
        for tool in tools:
            assert "tenant_id" not in tool["inputSchema"]["properties"]

        expect("GET", f"{ROOT}/members/{ACTOR}", {"id": ACTOR, "name": "An", "balance": -5000})
        call = {"name": "get_balance", "arguments": {}}
        result = await rpc(3, "tools/call", call)
        balance = json.loads(result["content"][0]["text"])
        assert balance["success"] is True
        assert balance["data"] == {"id": ACTOR, "name": "An", "balance": -5000}

        expect("GET", f"{ROOT}/members/{ACTOR}", httpx.Response(403, json={"detail": "Archived"}))
        failed = await rpc(4, "tools/call", call)
        assert not failed.get("isError")
        assert json.loads(failed["content"][0]["text"]) == {
            "success": False, "message": "Archived", "data": None,
        }


async def test_missing_context_is_not_a_domain_failure():
    with pytest.raises(RuntimeError, match="tenant_id"):
        await main.list_members()
