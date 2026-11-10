#!/usr/bin/env python3
"""Seed a demo tenant with 10 members: 5 real accounts and 5 ghosts.

Idempotent: every row uses a fixed id, so re-running only fills in what is
missing. Run inside the backend container:

    docker compose exec backend python scripts/seed_demo_tenant.py

It also seeds two cash-outs (which create their settlement transfers), one
open event with RSVPs, and a welcome notification per side so the share
portal has something to render.
"""

import asyncio
import os
import sys
import uuid
from datetime import UTC, datetime, timedelta

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from courtpay.auth.password import hash_password
from courtpay.config import settings
from courtpay.models.bank_config import BankConfig
from courtpay.models.cash_out import CashOut
from courtpay.models.event import Event, EventVote
from courtpay.models.notification import Notification
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.cash_outs.service import CashOutService

TENANT_ID = uuid.UUID("c0ab5593-e69d-4840-8ecc-d413b3a45b85")
SHARE_TOKEN = uuid.UUID("741b9fe2-2c40-42e9-be2f-98222da98083")
TENANT_NAME = "Sân Cầu Lông Demo"
INVITE_CODE = "DEMO10"

REAL_PASSWORD = "Demo1234!"

# (member id, user id, name, email, phone, role)
REAL_MEMBERS = [
    (
        uuid.UUID("c32dbe56-f6bd-44e8-b920-c4dd776f6849"),
        uuid.UUID("c32dbe56-f6bd-44e8-b920-c4dd776f6849"),
        "Nguyễn Văn An",
        "an.owner@demo10.dev",
        "+84901000001",
        "owner",
    ),
    (
        uuid.UUID("81b7a95e-11cb-4264-8300-7442d62c2337"),
        uuid.UUID("81b7a95e-11cb-4264-8300-7442d62c2337"),
        "Trần Thị Bình",
        "binh@demo10.dev",
        "+84901000002",
        "member",
    ),
    (
        uuid.UUID("ed2148ef-21e0-40c4-b2fc-586ce4208776"),
        uuid.UUID("ed2148ef-21e0-40c4-b2fc-586ce4208776"),
        "Lê Minh Châu",
        "chau@demo10.dev",
        "+84901000003",
        "member",
    ),
    (
        uuid.UUID("e1c6c406-a52c-4199-90cc-b74a22266b19"),
        uuid.UUID("e1c6c406-a52c-4199-90cc-b74a22266b19"),
        "Phạm Quốc Dũng",
        "dung@demo10.dev",
        "+84901000004",
        "member",
    ),
    (
        uuid.UUID("3064451f-c291-44b1-bffe-af3688bd1621"),
        uuid.UUID("3064451f-c291-44b1-bffe-af3688bd1621"),
        "Hoàng Thu Em",
        "em@demo10.dev",
        "+84901000005",
        "member",
    ),
]

# (member id, name, phone, pin)
GHOST_MEMBERS = [
    (
        uuid.UUID("6b46ce8d-7ee4-4294-b5df-27d3b6d159ef"),
        "Võ Minh Khoa",
        "+84902000001",
        "246810",
    ),
    (
        uuid.UUID("6be3deae-d15d-4b89-bda1-d2d1c400177d"),
        "Đặng Thị Lan",
        "+84902000002",
        "135790",
    ),
    (
        uuid.UUID("456178a3-7b77-4f54-9022-ab63327572b2"),
        "Bùi Văn Nam",
        "+84902000003",
        "112233",
    ),
    (
        uuid.UUID("97434bb6-c914-4316-a80f-d0feb38ee631"),
        "Ngô Thị Oanh",
        "+84902000004",
        "445566",
    ),
    (
        uuid.UUID("fff282b4-6b30-401a-b555-21069e30b7e6"),
        "Đỗ Hữu Phúc",
        "+84902000005",
        "778899",
    ),
]

EVENT_ID = uuid.UUID("f530d499-362e-4b81-8868-7e6a88547f60")


async def _ensure_tenant(session: AsyncSession) -> Tenant:
    tenant = await session.get(Tenant, TENANT_ID)
    if tenant is None:
        tenant = Tenant(
            id=TENANT_ID,
            name=TENANT_NAME,
            invite_code=INVITE_CODE,
            share_token=SHARE_TOKEN,
        )
        session.add(tenant)
        await session.flush()
    return tenant


async def _ensure_bank_config(session: AsyncSession) -> None:
    existing = (
        await session.execute(
            select(BankConfig).where(BankConfig.tenant_id == TENANT_ID)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return
    session.add(
        BankConfig(
            id=uuid.uuid4(),
            tenant_id=TENANT_ID,
            bank_bin="970436",
            bank_name="Ngân hàng TMCP Ngoại thương Việt Nam",
            bank_short_name="Vietcombank",
            bank_account_number="1029384756",
            bank_account_name="SAN CAU LONG DEMO",
            is_default=True,
        )
    )
    await session.flush()


async def _ensure_real_members(session: AsyncSession) -> list[TenantMember]:
    members: list[TenantMember] = []
    for member_id, user_id, name, email, phone, role in REAL_MEMBERS:
        user = await session.get(User, user_id)
        if user is None:
            user = User(
                id=user_id,
                email=email,
                password_hash=hash_password(REAL_PASSWORD),
                name=name,
                phone=phone,
                email_verified_at=datetime.now(UTC),
            )
            session.add(user)
            await session.flush()

        member = await session.get(TenantMember, member_id)
        if member is None:
            member = TenantMember(
                id=member_id,
                tenant_id=TENANT_ID,
                user_id=user_id,
                name=name,
                phone=phone,
                email=email,
                role=role,
                balance=0,
            )
            session.add(member)
            await session.flush()
        members.append(member)
    return members


async def _ensure_ghost_members(session: AsyncSession) -> list[TenantMember]:
    members: list[TenantMember] = []
    for member_id, name, phone, pin in GHOST_MEMBERS:
        member = await session.get(TenantMember, member_id)
        if member is None:
            member = TenantMember(
                id=member_id,
                tenant_id=TENANT_ID,
                user_id=None,
                name=name,
                phone=phone,
                role="member",
                balance=0,
                pin_hash=hash_password(pin),
            )
            session.add(member)
            await session.flush()
        members.append(member)
    return members


async def _ensure_cash_out(
    session: AsyncSession,
    *,
    title: str,
    paid_by: uuid.UUID,
    created_by: uuid.UUID,
    participant_ids: list[uuid.UUID],
    amount: int,
    description: str,
    category: str,
    notes: str | None = None,
) -> None:
    existing = (
        await session.execute(
            select(CashOut).where(
                CashOut.tenant_id == TENANT_ID, CashOut.title == title
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return

    service = CashOutService(session)
    await service.create(
        tenant_id=TENANT_ID,
        created_by=created_by,
        paid_by=paid_by,
        title=title,
        category=category,
        notes=notes,
        line_items_data=[
            {
                "description": description,
                "quantity": 1,
                "unit_price": amount,
                "split_type": "equal",
                "participant_ids": participant_ids,
            }
        ],
    )


async def _ensure_event(
    session: AsyncSession,
    real: list[TenantMember],
) -> None:
    event = await session.get(Event, EVENT_ID)
    if event is not None:
        return

    start = datetime.now(UTC) + timedelta(days=6)
    start = start.replace(hour=11, minute=0, second=0, microsecond=0)
    event = Event(
        id=EVENT_ID,
        tenant_id=TENANT_ID,
        title="Giao lưu cuối tuần",
        description="Mang theo cầu và nước uống. Có mặt trước 10 phút.",
        location="Sân 3 - ABC",
        start_time=start,
        end_time=start + timedelta(hours=2),
        created_by_member_id=real[0].id,
        status="open",
    )
    session.add(event)
    await session.flush()

    for member, kind in ((real[0], "yes"), (real[1], "yes"), (real[2], "no")):
        session.add(
            EventVote(
                id=uuid.uuid4(),
                event_id=event.id,
                voter_member_id=member.id,
                voter_name_snapshot=member.name,
                voter_user_id=member.user_id,
                vote_kind=kind,
            )
        )
    await session.flush()


async def _ensure_notifications(
    session: AsyncSession,
    real: list[TenantMember],
    ghosts: list[TenantMember],
) -> None:
    for member, title, message in (
        (
            real[1],
            "Chào mừng đến Sân Cầu Lông Demo",
            "Nhóm đã sẵn sàng. Xem vị thế và các khoản chi của bạn ở cổng thành viên.",
        ),
        (
            ghosts[0],
            "Chào mừng đến Sân Cầu Lông Demo",
            "Bạn đã đăng nhập bằng PIN. Xem vị thế và các khoản chi của bạn ở đây.",
        ),
    ):
        existing = (
            await session.execute(
                select(Notification).where(
                    Notification.tenant_id == TENANT_ID,
                    Notification.member_id == member.id,
                    Notification.title == title,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            continue
        session.add(
            Notification(
                id=uuid.uuid4(),
                tenant_id=TENANT_ID,
                member_id=member.id,
                type="system",
                title=title,
                message=message,
                notif_metadata={},
                is_read=False,
                delivery_status={},
                has_pending=False,
            )
        )
    await session.flush()


async def seed() -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        await _ensure_tenant(session)
        await _ensure_bank_config(session)
        real = await _ensure_real_members(session)
        ghosts = await _ensure_ghost_members(session)

        everyone = [member.id for member in real + ghosts]
        await _ensure_cash_out(
            session,
            title="Tiền sân tháng 11",
            paid_by=real[0].id,
            created_by=real[0].id,
            participant_ids=everyone,
            amount=1_000_000,
            description="Sân tháng 11 (10 buổi)",
            category="booking",
            notes="Chia đều cho 10 thành viên.",
        )
        await _ensure_cash_out(
            session,
            title="Cầu và nước",
            paid_by=real[1].id,
            created_by=real[1].id,
            participant_ids=[
                real[1].id,
                real[2].id,
                real[3].id,
                real[4].id,
                ghosts[0].id,
                ghosts[1].id,
            ],
            amount=300_000,
            description="2 ống cầu + nước",
            category="equipment",
        )
        await _ensure_event(session, real)
        await _ensure_notifications(session, real, ghosts)
        await session.commit()

    await engine.dispose()

    print("Seed complete.")
    print(f"Tenant:     {TENANT_NAME} ({TENANT_ID})")
    print(f"Invite code: {INVITE_CODE}")
    print(f"Share path: /t/{TENANT_ID}/share?share_token={SHARE_TOKEN}")
    print("Real members (password: Demo1234!):")
    for _, _, name, email, phone, role in REAL_MEMBERS:
        print(f"  {name:<18} {email:<24} {phone}  role={role}")
    print("Ghost members (PIN):")
    for _, name, phone, pin in GHOST_MEMBERS:
        print(f"  {name:<18} {phone}  PIN={pin}")


if __name__ == "__main__":
    asyncio.run(seed())
