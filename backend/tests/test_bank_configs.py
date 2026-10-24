import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import create_token
from courtpay.models.bank_config import BankConfig
from courtpay.models.transfer import Transfer
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.transfers.service import TransferService


@pytest.mark.asyncio
async def test_list_bank_configs_empty(client: AsyncClient, auth_headers: dict, test_tenant: Tenant, admin_member: TenantMember):
    """List returns empty for tenant with no configs"""
    response = await client.get(
        f"/api/tenants/{test_tenant.id}/bank-configs",
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_create_bank_config_as_admin(
    client: AsyncClient,
    auth_headers: dict,
    test_tenant: Tenant,
    admin_member: TenantMember,
):
    """Admin can create bank config"""
    response = await client.post(
        f"/api/tenants/{test_tenant.id}/bank-configs",
        headers=auth_headers,
        json={
            "bank_bin": "970415",
            "bank_account_number": "1234567890",
            "bank_account_name": "NGUYEN VAN A",
            "is_default": True,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["bank_bin"] == "970415"
    assert data["bank_short_name"] == "VietinBank"
    assert data["is_default"] is True
    assert data["tenant_id"] == str(test_tenant.id)


@pytest.mark.asyncio
async def test_create_bank_config_as_member_forbidden(
    client: AsyncClient,
    member_auth_headers: dict,
    test_tenant: Tenant,
    regular_member: TenantMember,
):
    """Regular member cannot create bank config"""
    response = await client.post(
        f"/api/tenants/{test_tenant.id}/bank-configs",
        headers=member_auth_headers,
        json={
            "bank_bin": "970415",
            "bank_account_number": "1234567890",
            "bank_account_name": "NGUYEN VAN A",
        },
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_get_bank_config(
    client: AsyncClient,
    auth_headers: dict,
    test_tenant: Tenant,
    admin_member: TenantMember,
    db_session: AsyncSession,
):
    """Get single bank config"""
    # Create a config first
    stmt = select(BankConfig).where(BankConfig.tenant_id == test_tenant.id)
    result = await db_session.execute(stmt)
    existing = result.scalar_one_or_none()
    if existing:
        await db_session.delete(existing)
        await db_session.commit()

    config = BankConfig(
        tenant_id=test_tenant.id,
        bank_bin="970436",
        bank_account_number="9876543210",
        bank_account_name="TRAN VAN B",
        bank_name="Ngân hàng TMCP Ngoại Thương Việt Nam",
        bank_short_name="Vietcombank",
        is_default=True,
    )
    db_session.add(config)
    await db_session.commit()
    await db_session.refresh(config)

    response = await client.get(
        f"/api/tenants/{test_tenant.id}/bank-configs/{config.id}",
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(config.id)
    assert data["bank_bin"] == "970436"
    assert data["bank_short_name"] == "Vietcombank"


@pytest.mark.asyncio
async def test_update_bank_config(
    client: AsyncClient,
    auth_headers: dict,
    test_tenant: Tenant,
    admin_member: TenantMember,
    db_session: AsyncSession,
):
    """Admin can update bank config"""
    config = BankConfig(
        tenant_id=test_tenant.id,
        bank_bin="970415",
        bank_account_number="1234567890",
        bank_account_name="NGUYEN VAN A",
        bank_name="Ngân hàng TMCP Công thương Việt Nam",
        bank_short_name="VietinBank",
        is_default=True,
    )
    db_session.add(config)
    await db_session.commit()
    await db_session.refresh(config)

    response = await client.patch(
        f"/api/tenants/{test_tenant.id}/bank-configs/{config.id}",
        headers=auth_headers,
        json={"bank_account_number": "9999999999"},
    )
    assert response.status_code == 200
    assert response.json()["bank_account_number"] == "9999999999"


@pytest.mark.asyncio
async def test_update_bank_config_as_member_forbidden(
    client: AsyncClient,
    member_auth_headers: dict,
    test_tenant: Tenant,
    regular_member: TenantMember,
    db_session: AsyncSession,
):
    """Regular member cannot update bank config"""
    config = BankConfig(
        tenant_id=test_tenant.id,
        bank_bin="970415",
        bank_account_number="1234567890",
        bank_account_name="NGUYEN VAN A",
        bank_name="Ngân hàng TMCP Công thương Việt Nam",
        bank_short_name="VietinBank",
        is_default=True,
    )
    db_session.add(config)
    await db_session.commit()
    await db_session.refresh(config)

    response = await client.patch(
        f"/api/tenants/{test_tenant.id}/bank-configs/{config.id}",
        headers=member_auth_headers,
        json={"bank_account_number": "9999999999"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_delete_bank_config(
    client: AsyncClient,
    auth_headers: dict,
    test_tenant: Tenant,
    admin_member: TenantMember,
    db_session: AsyncSession,
):
    """Admin can delete bank config"""
    config = BankConfig(
        tenant_id=test_tenant.id,
        bank_bin="970415",
        bank_account_number="1234567890",
        bank_account_name="NGUYEN VAN A",
        bank_name="Ngân hàng TMCP Công thương Việt Nam",
        bank_short_name="VietinBank",
        is_default=True,
    )
    db_session.add(config)
    await db_session.commit()
    await db_session.refresh(config)

    response = await client.delete(
        f"/api/tenants/{test_tenant.id}/bank-configs/{config.id}",
        headers=auth_headers,
    )
    assert response.status_code == 204

    # Verify deleted
    stmt = select(BankConfig).where(BankConfig.id == config.id)
    result = await db_session.execute(stmt)
    assert result.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_delete_bank_config_as_member_forbidden(
    client: AsyncClient,
    member_auth_headers: dict,
    test_tenant: Tenant,
    regular_member: TenantMember,
    db_session: AsyncSession,
):
    """Regular member cannot delete bank config"""
    config = BankConfig(
        tenant_id=test_tenant.id,
        bank_bin="970415",
        bank_account_number="1234567890",
        bank_account_name="NGUYEN VAN A",
        bank_name="Ngân hàng TMCP Công thương Việt Nam",
        bank_short_name="VietinBank",
        is_default=True,
    )
    db_session.add(config)
    await db_session.commit()
    await db_session.refresh(config)

    response = await client.delete(
        f"/api/tenants/{test_tenant.id}/bank-configs/{config.id}",
        headers=member_auth_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_only_one_default_per_tenant(
    client: AsyncClient,
    auth_headers: dict,
    test_tenant: Tenant,
    admin_member: TenantMember,
    db_session: AsyncSession,
):
    """Setting is_default=true unsets previous default"""
    # Clear existing configs
    stmt = select(BankConfig).where(BankConfig.tenant_id == test_tenant.id)
    result = await db_session.execute(stmt)
    for config in result.scalars().all():
        await db_session.delete(config)
    await db_session.commit()

    # Create first default
    r1 = await client.post(
        f"/api/tenants/{test_tenant.id}/bank-configs",
        headers=auth_headers,
        json={
            "bank_bin": "970415",
            "bank_account_number": "111",
            "bank_account_name": "A",
            "is_default": True,
        },
    )
    assert r1.status_code == 201
    first_id = r1.json()["id"]

    # Create second default
    r2 = await client.post(
        f"/api/tenants/{test_tenant.id}/bank-configs",
        headers=auth_headers,
        json={
            "bank_bin": "970436",
            "bank_account_number": "222",
            "bank_account_name": "B",
            "is_default": True,
        },
    )
    assert r2.status_code == 201

    # First should no longer be default
    stmt = select(BankConfig).where(
        BankConfig.id == uuid.UUID(first_id),
        BankConfig.tenant_id == test_tenant.id,
    )
    result = await db_session.execute(stmt)
    first_config = result.scalar_one_or_none()
    assert first_config is not None
    assert first_config.is_default is False

    # Verify only one default exists
    stmt = select(BankConfig).where(
        BankConfig.tenant_id == test_tenant.id,
        BankConfig.is_default == True,
    )
    result = await db_session.execute(stmt)
    defaults = list(result.scalars().all())
    assert len(defaults) == 1
    assert defaults[0].bank_bin == "970436"


@pytest.mark.asyncio
async def test_tenant_isolation(
    client: AsyncClient,
    auth_headers: dict,
    db_session: AsyncSession,
    test_user: User,
    admin_member: TenantMember,
):
    """Configs from one tenant are not visible to another"""
    # Create two tenants
    tenant1 = Tenant(id=uuid.uuid4(), name="Tenant A", invite_code="t1")
    tenant2 = Tenant(id=uuid.uuid4(), name="Tenant B", invite_code="t2")
    db_session.add_all([tenant1, tenant2])
    await db_session.commit()

    # Create member for tenant1 with admin role
    member1 = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant1.id,
        user_id=test_user.id,
        name="Admin",
        role="admin",
    )
    db_session.add(member1)
    await db_session.commit()

    # Create bank config for tenant1
    config1 = BankConfig(
        tenant_id=tenant1.id,
        bank_bin="970415",
        bank_account_number="111",
        bank_account_name="Tenant A",
        bank_name="Ngân hàng TMCP Công thương Việt Nam",
        bank_short_name="VietinBank",
        is_default=True,
    )
    db_session.add(config1)

    # Create bank config for tenant2
    config2 = BankConfig(
        tenant_id=tenant2.id,
        bank_bin="970436",
        bank_account_number="222",
        bank_account_name="Tenant B",
        bank_name="Ngân hàng TMCP Ngoại Thương Việt Nam",
        bank_short_name="Vietcombank",
        is_default=True,
    )
    db_session.add(config2)
    await db_session.commit()

    # Get auth headers for tenant1
    token = create_token(str(test_user.id))
    headers = {"Authorization": f"Bearer {token}"}

    # List configs for tenant1 - should only see config1
    response = await client.get(
        f"/api/tenants/{tenant1.id}/bank-configs",
        headers=headers,
    )
    assert response.status_code == 200
    configs = response.json()
    assert len(configs) == 1
    assert configs[0]["bank_bin"] == "970415"

    # Try to get tenant2's config using tenant1's member - should fail
    response = await client.get(
        f"/api/tenants/{tenant1.id}/bank-configs/{config2.id}",
        headers=headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_bank_list_endpoint(client: AsyncClient, auth_headers: dict):
    """Bank list returns all banks"""
    response = await client.get("/api/bank-list", headers=auth_headers)
    assert response.status_code == 200
    banks = response.json()
    assert len(banks) > 0
    assert any(b["shortName"] == "VietinBank" for b in banks)
    assert any(b["shortName"] == "Vietcombank" for b in banks)


@pytest.mark.asyncio
async def test_generate_bank_qr_uses_tenant_bank_config(
    client: AsyncClient,
    auth_headers: dict,
    db_session: AsyncSession,
    test_user: User,
    test_tenant: Tenant,
):
    """Generate bank QR uses tenant BankConfig when available"""
    # Create two members
    payer = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Payer",
        role="member",
    )
    receiver = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Receiver",
        role="member",
    )
    db_session.add_all([payer, receiver])
    await db_session.commit()

    # Create default bank config for tenant
    config = BankConfig(
        tenant_id=test_tenant.id,
        bank_bin="970415",
        bank_account_number="1234567890",
        bank_account_name="CLUB ACCOUNT",
        bank_name="Ngân hàng TMCP Công thương Việt Nam",
        bank_short_name="VietinBank",
        is_default=True,
    )
    db_session.add(config)
    await db_session.commit()

    # Create a bank transfer
    transfer_service = TransferService(db_session)
    transfer = await transfer_service.create(
        tenant_id=test_tenant.id,
        cash_out_id=None,
        from_id=payer.id,
        to_id=receiver.id,
        amount=50000,
        description="Test transfer",
        created_by=payer.id,
        status="pending",
        settlement_method="bank_transfer",
        source="manual",
    )
    await db_session.commit()

    # Generate QR without bank_config_id - should use default
    response = await client.post(
        f"/api/tenants/{test_tenant.id}/payments/bank-transfer-requests",
        headers=auth_headers,
        json={"transfer_id": str(transfer.id)},
    )
    assert response.status_code == 201
    data = response.json()
    # Should use tenant's default bank config
    assert data["bank_bin"] == "970415"
    assert data["bank_account_number"] == "1234567890"
    assert data["bank_account_name"] == "CLUB ACCOUNT"
    assert "qr_payload" in data


@pytest.mark.asyncio
async def test_generate_bank_qr_uses_specific_bank_config(
    client: AsyncClient,
    auth_headers: dict,
    db_session: AsyncSession,
    test_user: User,
    test_tenant: Tenant,
):
    """Generate bank QR uses specific BankConfig when bank_config_id provided"""
    # Create two members
    payer = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Payer",
        role="member",
    )
    receiver = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Receiver",
        role="member",
    )
    db_session.add_all([payer, receiver])
    await db_session.commit()

    # Create default bank config
    default_config = BankConfig(
        tenant_id=test_tenant.id,
        bank_bin="970415",
        bank_account_number="1111111111",
        bank_account_name="DEFAULT",
        bank_name="Ngân hàng TMCP Công thương Việt Nam",
        bank_short_name="VietinBank",
        is_default=True,
    )
    db_session.add(default_config)

    # Create specific bank config
    specific_config = BankConfig(
        tenant_id=test_tenant.id,
        bank_bin="970436",
        bank_account_number="2222222222",
        bank_account_name="SPECIFIC",
        bank_name="Ngân hàng TMCP Ngoại Thương Việt Nam",
        bank_short_name="Vietcombank",
        is_default=False,
    )
    db_session.add(specific_config)
    await db_session.commit()

    # Create a bank transfer
    transfer_service = TransferService(db_session)
    transfer = await transfer_service.create(
        tenant_id=test_tenant.id,
        cash_out_id=None,
        from_id=payer.id,
        to_id=receiver.id,
        amount=50000,
        description="Test transfer",
        created_by=payer.id,
        status="pending",
        settlement_method="bank_transfer",
        source="manual",
    )
    await db_session.commit()

    # Generate QR with bank_config_id - should use specific config
    response = await client.post(
        f"/api/tenants/{test_tenant.id}/payments/bank-transfer-requests",
        headers=auth_headers,
        json={
            "transfer_id": str(transfer.id),
            "bank_config_id": str(specific_config.id),
        },
    )
    assert response.status_code == 201
    data = response.json()
    # Should use specific config, not default
    assert data["bank_bin"] == "970436"
    assert data["bank_account_number"] == "2222222222"
    assert data["bank_account_name"] == "SPECIFIC"
    assert "qr_payload" in data


@pytest.mark.asyncio
async def test_generate_bank_qr_invalid_bank_config_id(
    client: AsyncClient,
    auth_headers: dict,
    db_session: AsyncSession,
    test_user: User,
    test_tenant: Tenant,
):
    """Generate bank QR raises error for invalid bank_config_id"""
    # Create two members
    payer = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Payer",
        role="member",
    )
    receiver = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Receiver",
        role="member",
    )
    db_session.add_all([payer, receiver])
    await db_session.commit()

    # Create a bank transfer
    transfer_service = TransferService(db_session)
    transfer = await transfer_service.create(
        tenant_id=test_tenant.id,
        cash_out_id=None,
        from_id=payer.id,
        to_id=receiver.id,
        amount=50000,
        description="Test transfer",
        created_by=payer.id,
        status="pending",
        settlement_method="bank_transfer",
        source="manual",
    )
    await db_session.commit()

    # Generate QR with non-existent bank_config_id
    fake_id = uuid.uuid4()
    response = await client.post(
        f"/api/tenants/{test_tenant.id}/payments/bank-transfer-requests",
        headers=auth_headers,
        json={
            "transfer_id": str(transfer.id),
            "bank_config_id": str(fake_id),
        },
    )
    assert response.status_code == 400
    assert "Bank config not found" in response.json()["detail"]


@pytest.mark.asyncio
async def test_generate_bank_qr_falls_back_to_user_bank_fields(
    client: AsyncClient,
    auth_headers: dict,
    db_session: AsyncSession,
    test_user: User,
    test_tenant: Tenant,
):
    """Generate bank QR falls back to user bank fields when no config exists"""
    # Create two members with user bank info
    payer = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Payer",
        role="member",
    )
    receiver = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Receiver",
        role="member",
    )
    db_session.add_all([payer, receiver])
    await db_session.commit()

    # Set up user's personal bank info
    test_user.bank_bin = "970418"
    test_user.bank_account_number = "9999999999"
    test_user.bank_account_name = "PERSONAL ACCOUNT"
    await db_session.commit()

    # Create a bank transfer
    transfer_service = TransferService(db_session)
    transfer = await transfer_service.create(
        tenant_id=test_tenant.id,
        cash_out_id=None,
        from_id=payer.id,
        to_id=receiver.id,
        amount=50000,
        description="Test transfer",
        created_by=payer.id,
        status="pending",
        settlement_method="bank_transfer",
        source="manual",
    )
    await db_session.commit()

    # Generate QR without bank_config_id and no tenant config
    response = await client.post(
        f"/api/tenants/{test_tenant.id}/payments/bank-transfer-requests",
        headers=auth_headers,
        json={"transfer_id": str(transfer.id)},
    )
    assert response.status_code == 201
    data = response.json()
    # Should fall back to user's personal bank fields
    assert data["bank_bin"] == "970418"
    assert data["bank_account_number"] == "9999999999"
    assert data["bank_account_name"] == "PERSONAL ACCOUNT"


@pytest.mark.asyncio
async def test_generate_bank_qr_no_config_no_user_bank_fails(
    client: AsyncClient,
    auth_headers: dict,
    db_session: AsyncSession,
    test_user: User,
    test_tenant: Tenant,
):
    """Generate bank QR fails when no config and no user bank fields"""
    # Create two members
    payer = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Payer",
        role="member",
    )
    receiver = TenantMember(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        user_id=test_user.id,
        name="Receiver",
        role="member",
    )
    db_session.add_all([payer, receiver])
    await db_session.commit()

    # Ensure user has no bank info
    test_user.bank_bin = None
    test_user.bank_account_number = None
    test_user.bank_account_name = None
    await db_session.commit()

    # Create a bank transfer
    transfer_service = TransferService(db_session)
    transfer = await transfer_service.create(
        tenant_id=test_tenant.id,
        cash_out_id=None,
        from_id=payer.id,
        to_id=receiver.id,
        amount=50000,
        description="Test transfer",
        created_by=payer.id,
        status="pending",
        settlement_method="bank_transfer",
        source="manual",
    )
    await db_session.commit()

    # Generate QR - should fail
    response = await client.post(
        f"/api/tenants/{test_tenant.id}/payments/bank-transfer-requests",
        headers=auth_headers,
        json={"transfer_id": str(transfer.id)},
    )
    assert response.status_code == 400
    assert "No bank transfer configuration found" in response.json()["detail"]
