"""Domain errors must reach the model as a readable failure envelope.

The MCP transport turns a raising tool into an HTTP 400 whose body the
Agno client replaces with "The MCP server may be unreachable or the
request timed out" — the model then tells the user "hệ thống gặp lỗi"
and nobody sees the real reason. Mutation tools therefore translate
their own ``ValueError`` into the same ``{success: false, message}``
envelope every other tool already returns.
"""

from __future__ import annotations

import pytest

from courtpay_mcp.tools._response import fail
from courtpay_mcp.tools.domain_errors import failure_envelope


@pytest.mark.asyncio
async def test_value_error_becomes_a_failure_envelope():
    @failure_envelope
    async def tool():
        raise ValueError("Custom split keys must exactly match participant names.")

    assert await tool() == fail(
        "Custom split keys must exactly match participant names."
    )


@pytest.mark.asyncio
async def test_successful_result_passes_through_untouched():
    payload = {"success": True, "message": "Created expense", "data": {"id": "x"}}

    @failure_envelope
    async def tool():
        return payload

    assert await tool() is payload


@pytest.mark.asyncio
async def test_unexpected_exceptions_still_raise():
    @failure_envelope
    async def tool():
        raise RuntimeError("database is down")

    with pytest.raises(RuntimeError, match="database is down"):
        await tool()


@pytest.mark.asyncio
async def test_public_tool_returns_the_envelope_instead_of_raising(db_session):
    """The registered (HTTP-facing) tool is the one the model actually calls."""
    from unittest.mock import patch

    from courtpay_mcp.main import create_expense as public_create_expense
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
    from tests.conftest import make_db_override

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    tenant_token = tenant_id_var.set(str(tenant.id))
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await public_create_expense(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="Court booking",
                category="booking",
                total_amount=300000,
                split_type="equal",
                participant_names=["Alice", "Alice", "Bob"],
            )
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    assert result["success"] is False
    assert "more than once" in result["message"]
