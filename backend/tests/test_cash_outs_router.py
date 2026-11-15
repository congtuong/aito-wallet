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
                "quantity": 1.5,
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
        assert data["line_items"][0]["quantity"] == 1.5
        assert data["line_items"][0]["amount"] == 1500

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_list_cash_outs_scopes_non_admin_to_own_expenses(db_session):
    tenant_id = uuid.uuid4()
    db_session.add(
        Tenant(id=tenant_id, name="Scoped Tenant", invite_code="scoped123")
    )
    await db_session.flush()

    me = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_id, name="Me", balance=0, role="member"
    )
    other = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_id, name="Other", balance=0, role="member"
    )
    db_session.add_all([me, other])
    await db_session.flush()

    mine = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=other.id,
        paid_by=other.id,
        title="Mine as participant",
        category="booking",
        total_amount=1000,
        status="open",
    )
    not_mine = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=other.id,
        paid_by=other.id,
        title="Not mine",
        category="booking",
        total_amount=2000,
        status="open",
    )
    db_session.add_all([mine, not_mine])
    await db_session.flush()

    from courtpay.models.cash_out import CashOutLineItem, CashOutLineSplit

    mine_line = CashOutLineItem(
        id=uuid.uuid4(),
        cash_out_id=mine.id,
        description="Mine",
        quantity=1,
        unit_price=1000,
        amount=1000,
        sort_order=0,
    )
    not_mine_line = CashOutLineItem(
        id=uuid.uuid4(),
        cash_out_id=not_mine.id,
        description="Not mine",
        quantity=1,
        unit_price=2000,
        amount=2000,
        sort_order=0,
    )
    db_session.add_all([mine_line, not_mine_line])
    await db_session.flush()
    db_session.add_all(
        [
            CashOutLineSplit(
                id=uuid.uuid4(),
                cash_out_line_item_id=mine_line.id,
                member_id=me.id,
                share_amount=1000,
            ),
            CashOutLineSplit(
                id=uuid.uuid4(),
                cash_out_line_item_id=not_mine_line.id,
                member_id=other.id,
                share_amount=2000,
            ),
        ]
    )
    await db_session.flush()

    async def override_get_db():
        yield db_session

    async def override_get_tenant_member(tenant_id: uuid.UUID = None):
        return me

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get(f"/api/tenants/{tenant_id}/cash-outs")

        assert response.status_code == 200, response.text
        ids = {item["id"] for item in response.json()["items"]}
        assert ids == {str(mine.id)}
    finally:
        app.dependency_overrides.clear()


def test_line_item_schema_rejects_more_than_three_decimals():
    import uuid as _uuid

    import pytest as _pytest
    from pydantic import ValidationError

    from courtpay.schemas.cash_out import CashOutLineItemCreate

    with _pytest.raises(ValidationError):
        CashOutLineItemCreate(
            description="Too precise",
            quantity=1.2345,
            unit_price=1000,
            participant_ids=[_uuid.uuid4()],
        )
