"""Tests for public MCP cash-out validation tools."""

from contextlib import asynccontextmanager
from unittest.mock import patch

import pytest

from app.tenant_context import tenant_id_var


@pytest.mark.asyncio
async def test_validate_cash_out_public_tool_returns_structured_result(db_session):
    from app.main import validate_cash_out
    from app.models.tenant import Tenant
    from app.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    @asynccontextmanager
    async def fake_get_db():
        yield db_session

    token = tenant_id_var.set(str(tenant.id))
    try:
        with patch("app.main.get_db", fake_get_db):
            result = await validate_cash_out(
                created_by_name="Alice",
                paid_by_name="Alice",
                category="booking",
                split_type="equal",
                participant_names=["Alice", "Bob", "Gina"],
                line_items=[
                    {
                        "description": "Court",
                        "quantity": 1,
                        "unit_price": 180000,
                        "participant_names": ["Alice", "Bob", "Gina"],
                    }
                ],
            )
    finally:
        tenant_id_var.reset(token)

    assert result["ok"] is False
    assert result["missing_members"] == ["Gina"]
    assert result["computed_total"] == 180000
