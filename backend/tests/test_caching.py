import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from courtpay.models.tenant_member import TenantMember
from courtpay.services.cache.service import InMemoryCacheService
from courtpay.services.transfers.service import TransferService


@pytest.mark.asyncio
async def test_in_memory_cache_service_crud():
    """InMemoryCacheService handles basic GET, SET, DELETE, and wildcards perfectly."""
    cache = InMemoryCacheService()

    # 1. Set & Get simple object
    await cache.set("test_key", {"foo": "bar"}, expire=60)
    val = await cache.get("test_key")
    assert val == {"foo": "bar"}

    # 2. Delete key
    await cache.delete("test_key")
    assert await cache.get("test_key") is None

    # 3. Wildcard pattern clear
    await cache.set("tenant:123:summary", "sum_val")
    await cache.set("tenant:123:list", "list_val")
    await cache.set("tenant:456:summary", "other_val")

    await cache.clear_pattern("tenant:123:*")

    assert await cache.get("tenant:123:summary") is None
    assert await cache.get("tenant:123:list") is None
    assert await cache.get("tenant:456:summary") == "other_val"


@pytest.mark.asyncio
async def test_transfer_service_get_summary_caching(db_session):
    """TransferService reads from cache first, and populates the cache if missing."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    cache = InMemoryCacheService()

    # Create target mock member
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="Cache Member",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)
    await db_session.commit()

    service = TransferService(db_session, cache=cache)

    # 1. First read: cache is empty, queries DB via session, populates cache
    with patch.object(service.session, "execute", new_callable=AsyncMock) as mock_execute:
        mock_result = MagicMock()
        mock_result.one.return_value = (0, 0)
        mock_result.scalar.return_value = 0
        mock_execute.return_value = mock_result

        # Call get_debt_summary
        summary = await service.get_debt_summary(tenant_id, member_id)

        # Verify DB was executed
        assert mock_execute.call_count > 0

        # Verify value is now cached
        cache_key = f"tenant:{tenant_id}:member:{member_id}:summary"
        cached_val = await cache.get(cache_key)
        assert cached_val is not None
        assert cached_val["my_pending_amount"] == 0

    # 2. Second read: reads directly from cache, does NOT query DB/session
    with patch.object(service.session, "execute", new_callable=AsyncMock) as mock_execute_second:
        cached_summary = await service.get_debt_summary(tenant_id, member_id)
        assert cached_summary["my_pending_amount"] == 0
        mock_execute_second.assert_not_called()


@pytest.mark.asyncio
async def test_transfer_creation_evicts_cache(db_session):
    """Transfer creation automatically invalidates and clears the cached tenant endpoints."""
    tenant_id = uuid.uuid4()
    from_member_id = uuid.uuid4()
    to_member_id = uuid.uuid4()
    cache = InMemoryCacheService()

    # The service validates that both parties are live members of the tenant.
    from courtpay.models.tenant_member import TenantMember

    db_session.add_all(
        [
            TenantMember(
                id=from_member_id, tenant_id=tenant_id, name="From", balance=0
            ),
            TenantMember(id=to_member_id, tenant_id=tenant_id, name="To", balance=0),
        ]
    )
    await db_session.flush()

    service = TransferService(db_session, cache=cache)

    # Pre-populate cache keys to simulate populated cache state
    summary_key_1 = f"tenant:{tenant_id}:member:{from_member_id}:summary"
    summary_key_2 = f"tenant:{tenant_id}:member:{to_member_id}:summary"

    await cache.set(summary_key_1, {"total_owe": 5000})
    await cache.set(summary_key_2, {"total_owe": 0})
    await cache.set(f"tenant:{tenant_id}:transfers:page:1", ["transfers_list"])

    # Mock DB transaction in TransferService
    with patch.object(service, "repo", spec=service.repo) as mock_repo:
        mock_repo.create = AsyncMock()

        with patch("courtpay.services.transfers.service.recalculate", new_callable=AsyncMock):
            with patch("courtpay.services.transfers.service.log_activity", new_callable=AsyncMock):

                # Execute a write operation (transfer creation)
                await service.create(
                    tenant_id=tenant_id,
                    cash_out_id=None,
                    from_id=from_member_id,
                    to_id=to_member_id,
                    amount=50_000,
                    description="Clear cache test",
                    created_by=to_member_id,
                    status="pending",
                    recalculate_balances=False,
                )

                # Verify all cached items for this tenant are evicted
                assert await cache.get(summary_key_1) is None
                assert await cache.get(summary_key_2) is None
                assert await cache.get(f"tenant:{tenant_id}:transfers:page:1") is None
