import uuid
import pytest
from httpx import ASGITransport, AsyncClient
from courtpay.database import get_db
from courtpay.main import app
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.cash_out import CashOut
from courtpay.shared.dependencies import get_tenant_member

@pytest.mark.asyncio
async def test_update_cash_out_with_line_items_router(db_session):
    # Setup
    tenant_id = uuid.uuid4()
    tenant = Tenant(id=tenant_id, name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member_id = uuid.uuid4()
    member = TenantMember(id=member_id, tenant_id=tenant_id, name="John", balance=0)
    db_session.add(member)
    await db_session.flush()

    cash_out_id = uuid.uuid4()
    cash_out = CashOut(
        id=cash_out_id,
        tenant_id=tenant_id,
        created_by=member_id,
        paid_by=member_id,
        title="Original Title",
        category="booking",
        total_amount=1000,
        status="open"
    )
    db_session.add(cash_out)
    await db_session.flush()

    # Dependency override
    async def override_get_db():
        yield db_session

    async def override_get_tenant_member(tenant_id: uuid.UUID = None):
        return member

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member

    # Test payload
    update_data = {
        "title": "Updated Title",
        "line_items": [
            {
                "description": "New item",
                "quantity": 1,
                "unit_price": 1000,
                "participant_ids": [str(member_id)],
                "split_type": "equal"
            }
        ]
    }

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.patch(
            f"/api/tenants/{tenant_id}/cash-outs/{cash_out_id}",
            json=update_data
        )

        # This is where it should fail with AttributeError if the fix is not applied
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Updated Title"
        assert len(data["line_items"]) == 1

    app.dependency_overrides.clear()
