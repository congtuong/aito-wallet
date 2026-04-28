import asyncio
import uuid
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.config import settings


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
        from app.models.bank_config import BankConfig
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

        # Create or Get Ghost Member
        member_id = uuid.UUID("f67650d8-6c86-46ef-921a-e2d97111d083")
        member = await session.get(TenantMember, member_id)
        if not member:
            member = TenantMember(
                id=member_id,
                tenant_id=tenant_id,
                name="Nguyễn Văn A",
                phone="0911111111",
                pin="1234",
                balance=150000,
                role="member",
            )
            session.add(member)
        else:
            member.pin = "1234"  # Ensure PIN is set

        # Create or Update Pending Transfer
        from app.models.transfer import Transfer

        transfer_stmt = select(Transfer).where(
            Transfer.from_member_id == member_id, Transfer.status == "pending"
        )
        transfer_result = await session.execute(transfer_stmt)
        transfer = transfer_result.scalar_one_or_none()
        if not transfer:
            transfer = Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                from_member_id=member_id,
                to_member_id=member_id,
                amount=50000,
                description="Thanh toán tiền sân tháng 4",
                status="pending",
                created_by=member_id,
                settlement_method="bank_transfer",
                source="ghost_portal",
            )
            session.add(transfer)
        else:
            transfer.settlement_method = "bank_transfer"

        await session.commit()

    await engine.dispose()
    print("Seed complete.")


if __name__ == "__main__":
    asyncio.run(seed())
