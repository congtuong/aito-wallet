"""The MCP tool envelope is uniform and deliberately separate from the REST one.

MCP tools are what the LLM calls; they answer

    {"success": true|false, "message": "...", "data": {…} | None}

That is the tool-protocol twin of the HTTP envelope (`{"ok": bool, "data": …}`
/ `{"ok": false, "error": {…}}`) used by the REST API. The key names differ on
purpose: the agent prompt, the execution interceptor, the reflection layer and
~100 tests read `success`, and no HTTP client ever parses an MCP result.

The one documented exception is the dry-run validator ``validate_cash_out``,
which answers a flat report (`ok`, `errors`, `warnings`, `normalized_draft`)
because the model consumes those fields directly.
"""

from __future__ import annotations

import pytest

from courtpay_mcp.tools._response import fail, ok


def test_ok_and_fail_have_exactly_the_documented_shape():
    assert ok("done", {"id": "x"}) == {
        "success": True,
        "message": "done",
        "data": {"id": "x"},
    }
    assert ok("done") == {"success": True, "message": "done", "data": None}
    assert fail("nope") == {"success": False, "message": "nope", "data": None}


@pytest.mark.asyncio
async def test_a_read_tool_answers_the_envelope(db_session):
    """Representative tool call: no payload may escape the envelope."""
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.tools.expense_tools import list_expenses

    tenant = Tenant(name="Envelope Court", invite_code="ENV123")
    db_session.add(tenant)
    await db_session.flush()
    db_session.add(TenantMember(tenant_id=tenant.id, name="Alice", balance=0))
    await db_session.flush()

    result = await list_expenses(db_session, str(tenant.id))

    assert set(result) == {"success", "message", "data"}
    assert result["success"] is True
    assert isinstance(result["message"], str)
