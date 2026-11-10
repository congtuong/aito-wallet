import asyncio
import os
import sys
import uuid

# Add the backend directory to sys.path so we can import courtpay.models
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.config import settings
from courtpay.auth.password import hash_password

# The demo ghost member's PIN, chosen by the script for the local demo
# tenant only. Printed at the end of the seed so the operator can sign in.
DEMO_PIN = "123456"


async def seed():
    engine = create_async_engine(settings.DATABASE_URL)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        # Create or Get Tenant
        tenant_id = uuid.UUID("9f7037cd-a18c-452c-81a9-4b809c3c196b")
        tenant = await session.get(Tenant, tenant_id)
        if not tenant:
            tenant = Tenant(id=tenant_id, name="Sân Cầu Lông ABC", invite_code="ABC123")
            session.add(tenant)

        # Create BankConfig for Tenant
        from courtpay.models.bank_config import BankConfig
        from sqlalchemy import select

        bank_stmt = select(BankConfig).where(BankConfig.tenant_id == tenant_id)
        bank_result = await session.execute(bank_stmt)
        if not bank_result.scalar_one_or_none():
            bank_config = BankConfig(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                bank_bin="970436",  # Vietcombank
                bank_name="Ngân hàng TMCP Ngoại thương Việt Nam",
                bank_short_name="Vietcombank",
                bank_account_number="1234567890",
                bank_account_name="CTY TNHH CAU LONG ABC",
                is_default=True,
            )
            session.add(bank_config)

        # Create or Get Member
        member_id = uuid.UUID("f67650d8-6c86-46ef-921a-e2d97111d083")
        member = await session.get(TenantMember, member_id)
        if not member:
            member = TenantMember(
                id=member_id,
                tenant_id=tenant_id,
                name="Nguyễn Văn A",
                phone="0911111111",
                balance=150000,
                role="member",
                pin_hash=hash_password(DEMO_PIN),
            )
            session.add(member)

        # Create or Update Pending Transfer (a top-up: the ghost member pays in,
        # so the transfer may not have the same member on both sides)
        from courtpay.models.transfer import Transfer

        transfer_stmt = select(Transfer).where(
            Transfer.to_member_id == member_id, Transfer.status == "pending"
        )
        transfer_result = await session.execute(transfer_stmt)
        transfer = transfer_result.scalar_one_or_none()
        if not transfer:
            transfer = Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                from_member_id=None,
                to_member_id=member_id,
                amount=50000,
                description="Thanh toán tiền sân tháng 4",
                status="pending",
                created_by=member_id,
                settlement_method="bank_transfer",
            )
            session.add(transfer)
        else:
            transfer.settlement_method = "bank_transfer"

        await session.commit()

    await engine.dispose()
    print(f"Seed complete. Ghost member PIN: {DEMO_PIN}")


if __name__ == "__main__":
    asyncio.run(seed())
