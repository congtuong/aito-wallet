"""Seed a scenario tenant for the agent regression suite.

The scenarios assume a group with members (Alice, Bob, Cuong, Dung), an
open expense ("cầu sân") and a pending transfer. Without that fixture
the assistant answers "there is no expense to close" — correctly, but the
scenario then fails for a reason that has nothing to do with the agent.

The tenant, its owner and its members are written with raw SQL (the
agents service keeps its own model classes, which drift from the live
schema). The expense and the transfer are created through the MCP tools
themselves, so the seeded data goes through the same code path the
assistant uses.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import text

from courtpay_agents.config import settings
from courtpay_agents.database import async_session_maker

SCENARIO_MEMBERS = ("Alice", "Bob", "Cuong", "Dung")


@dataclass
class SeededTenant:
    tenant_id: str
    member_id: str
    user_id: str
    email: str
    member_names: tuple[str, ...]
    # A non-admin member that has its own login, so an eval can act as
    # a plain member and check the authorization boundary.
    member_actor_id: str = ""
    member_actor_user_id: str = ""


async def _mcp_call(tool: str, arguments: dict, *, tenant_id: str, member_id: str) -> dict:
    """Call one MCP tool against the local MCP server."""
    from courtpay_agents.agent.tools.mcp_catalog import mcp_session

    headers = {
        "X-MCP-API-Key": settings.MCP_API_KEY or "",
        "X-Tenant-Id": tenant_id,
        "X-Member-Id": member_id,
    }
    async with mcp_session(headers) as session:
        result = await session.call_tool(tool, arguments)
        texts = [block.text for block in result.content if hasattr(block, "text")]
        return {"text": "\n".join(texts), "is_error": bool(result.is_error)}


def _uuid_params(params: dict, dialect: str) -> dict:
    """Bind UUIDs the way the driver expects.

    asyncpg wants ``uuid.UUID`` objects, the SQLite test database wants
    strings.
    """
    if dialect.startswith("postgresql"):
        return params
    return {
        key: str(value) if isinstance(value, uuid.UUID) else value
        for key, value in params.items()
    }


async def _safe_call(tool: str, arguments: dict, *, tenant_id: str, member_id: str) -> dict:
    """Call an MCP tool, tolerating an MCP server that is not running.

    The offline test suite has no MCP server; the seed then runs without
    the expense/transfer fixture.
    """
    try:
        return await _mcp_call(
            tool, arguments, tenant_id=tenant_id, member_id=member_id
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[seed] {tool} unavailable: {type(exc).__name__}: {exc}")
        return {"text": "", "is_error": True}


async def _insert_tenant(db, tenant_id, prefix: str) -> None:
    """Insert the tenant row."""
    await db.execute(
        text(
            "INSERT INTO tenants (id, name, invite_code, share_token, created_at) "
            "VALUES (:id, :name, :invite, :share, CURRENT_TIMESTAMP)"
        ),
        _uuid_params(
            {
                "id": tenant_id,
                "name": f"Sim {prefix}",
                "invite": f"sim{prefix}"[:11],
                "share": uuid.uuid4(),
            },
            db.bind.dialect.name,
        ),
    )


async def _insert_user(db, user_id, email: str, name: str, now) -> None:
    """Insert a user row without a bank account."""
    await db.execute(
        text(
            "INSERT INTO users (id, email, password_hash, name, email_verified_at, "
            "webhook_secret, password_version, created_at) "
            "VALUES (:id, :email, 'x', :name, :verified, 'seed', 0, CURRENT_TIMESTAMP)"
        ),
        _uuid_params(
            {
                "id": user_id,
                "email": email,
                "name": name,
                "verified": now,
            },
            db.bind.dialect.name,
        ),
    )


async def _insert_user_with_bank(
    db, user_id, email: str, name: str, now, account: str
) -> None:
    """Insert a user row with a bank account."""
    await db.execute(
        text(
            "INSERT INTO users (id, email, password_hash, name, email_verified_at, "
            "bank_bin, bank_account_number, bank_account_name, webhook_secret, "
            "password_version, created_at) "
            "VALUES (:id, :email, 'x', :name, :verified, '970436', :account, :name, "
            "'seed', 0, CURRENT_TIMESTAMP)"
        ),
        _uuid_params(
            {
                "id": user_id,
                "email": email,
                "name": name,
                "verified": now,
                "account": account,
            },
            db.bind.dialect.name,
        ),
    )


async def _insert_member(
    db, member_id, tenant_id, user_id, name: str, phone: str, role: str
) -> None:
    """Insert a tenant member row."""
    await db.execute(
        text(
            "INSERT INTO tenant_members "
            "(id, tenant_id, user_id, name, phone, balance, role, joined_at, created_at, auth_version) "
            "VALUES (:id, :tenant, :user, :name, :phone, 0, :role, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0)"
        ),
        _uuid_params(
            {
                "id": member_id,
                "tenant": tenant_id,
                "user": user_id,
                "name": name,
                "phone": phone,
                "role": role,
            },
            db.bind.dialect.name,
        ),
    )


async def _insert_scenario_members(db, tenant_id, prefix: str, now) -> None:
    """Insert the scenario members, each with a bank account."""
    for index, name in enumerate(SCENARIO_MEMBERS):
        # Every member gets a user row with a bank account: the QR
        # settle flows need the receiver's account, and a member
        # without one answers "not linked" before the flow can be
        # tested.
        member_user_id = uuid.uuid4()
        await _insert_user_with_bank(
            db,
            member_user_id,
            f"sim-{name.lower()}-{prefix}@example.test",
            name,
            now,
            f"1000{prefix[:6]}{index:04d}",
        )
        await _insert_member(
            db,
            uuid.uuid4(),
            tenant_id,
            member_user_id,
            name,
            f"+8491000{prefix[:4]}{index:02d}",
            "member",
        )


async def _insert_bank_config(db, tenant_id) -> None:
    """Insert the default bank account of the tenant.

    A default bank account for the tenant: without one the QR
    settle flows cannot produce a batch, so the assistant stops
    with "not linked" before the flow can be tested.
    """
    await db.execute(
        text(
            "INSERT INTO bank_configs "
            "(id, tenant_id, bank_bin, bank_name, bank_short_name, "
            "bank_account_number, bank_account_name, is_default, created_at) "
            "VALUES (:id, :tenant, '970436', 'Ngân hàng Nhà nước Việt Nam', 'VietQR', "
            "'0000000000000000', 'Sim Owner', true, CURRENT_TIMESTAMP)"
        ),
        _uuid_params(
            {"id": uuid.uuid4(), "tenant": tenant_id},
            db.bind.dialect.name,
        ),
    )


async def _seed_core_rows(db, prefix: str, tenant_id, user_id, member_id, now) -> tuple:
    """Insert the tenant, its owner and the plain member with a login."""
    await _insert_tenant(db, tenant_id, prefix)
    await _insert_user(db, user_id, f"sim-{prefix}@example.test", "Sim Owner", now)
    await _insert_member(
        db, member_id, tenant_id, user_id, "Sim Owner", f"+8490000{prefix[:6]}", "owner"
    )
    # A plain member with a login of its own: the authorization
    # evals act as this member, not as the owner.
    actor_user_id = uuid.uuid4()
    actor_member_id = uuid.uuid4()
    await _insert_user(
        db, actor_user_id, f"sim-member-{prefix}@example.test", "Sim Member", now
    )
    await _insert_member(
        db,
        actor_member_id,
        tenant_id,
        actor_user_id,
        "Sim Member",
        f"+8492000{prefix[:6]}",
        "member",
    )
    return actor_member_id, actor_user_id


async def _close_old_expense(old_expense: dict, tenant_id, member_id) -> None:
    """Close the "phi cũ" expense so it leaves a pending transfer."""
    if old_expense.get("is_error"):
        return
    import re as _re

    _match = _re.search(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
        old_expense.get("text", ""),
    )
    if _match:
        await _safe_call(
            "close_expense",
            {"cash_out_id": _match.group(0)},
            tenant_id=str(tenant_id),
            member_id=str(member_id),
        )


async def _seed_mcp_fixture(tenant_id, member_id) -> None:
    """Create the expense and the transfers through the MCP tools."""
    # The expense and the transfer go through the MCP tools, the same path
    # the assistant uses, so the fixture data is shaped like real data.
    expense = await _safe_call(
        "create_expense",
        {
            "created_by_name": "Alice",
            "paid_by_name": "Alice",
            "title": "cầu sân",
            "category": "booking",
            "total_amount": 400000,
            "split_type": "equal",
            # The requester does NOT take part in this one: the scenarios
            # that create a "cầu sân" of their own must not collide
            # with it. The requester's own debt comes from "phi cũ".
            "participant_names": list(SCENARIO_MEMBERS),
        },
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )
    # A settled expense leaves a pending transfer, so the debt views and
    # the settle flows have something real to work on.
    old_expense = await _safe_call(
        "create_expense",
        {
            "created_by_name": "Alice",
            "paid_by_name": "Alice",
            "title": "phi cũ",
            "category": "other",
            "total_amount": 100000,
            "split_type": "equal",
            "participant_names": ["Sim Owner", "Alice"],
        },
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )
    await _close_old_expense(old_expense, tenant_id, member_id)
    transfer = await _safe_call(
        "create_transfer",
        {
            # Bob owes Alice — the debt views have something to show.
            "from_name": "Bob",
            "to_name": "Alice",
            "amount": 100000,
            "description": "seeded transfer",
            "created_by_name": "Sim Owner",
        },
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )
    # The requester (Sim Owner) owes Alice and Bob, so the settle flows
    # have a debt of their own to work on.
    owner_debt_alice = await _safe_call(
        "create_transfer",
        {
            "from_name": "Sim Owner",
            "to_name": "Alice",
            "amount": 100000,
            "description": "seeded debt of the requester",
            "created_by_name": "Sim Owner",
        },
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )
    owner_debt_bob = await _safe_call(
        "create_transfer",
        {
            "from_name": "Sim Owner",
            "to_name": "Bob",
            "amount": 50000,
            "description": "seeded debt of the requester",
            "created_by_name": "Sim Owner",
        },
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )
    if expense.get("is_error") or transfer.get("is_error") or owner_debt_alice.get("is_error"):
        # The seed is best-effort: the scenarios that need the fixture
        # will report the missing data themselves.
        print(f"[seed] expense={expense.get('text', '')[:200]}")
        print(f"[seed] transfer={transfer.get('text', '')[:200]}")


async def seed_scenario_tenant() -> SeededTenant:
    """Create a tenant with the fixture the scenarios expect."""
    prefix = uuid.uuid4().hex[:8]
    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    email = f"sim-{prefix}@example.test"
    now = datetime.now(timezone.utc)

    async with async_session_maker() as db:
        actor_member_id, actor_user_id = await _seed_core_rows(
            db, prefix, tenant_id, user_id, member_id, now
        )
        await _insert_scenario_members(db, tenant_id, prefix, now)
        await _insert_bank_config(db, tenant_id)
        await db.commit()

    await _seed_mcp_fixture(tenant_id, member_id)

    return SeededTenant(
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        user_id=str(user_id),
        email=email,
        member_names=SCENARIO_MEMBERS,
        member_actor_id=str(actor_member_id),
        member_actor_user_id=str(actor_user_id),
    )


# Child tables that reference the tenant, in deletion order. Every entry
# is a (table, delete statement) pair: a table that hangs off another
# table has no `tenant_id` of its own, so it is deleted through its
# parent.
_CHILD_TABLES: tuple[tuple[str, str], ...] = (
    ("activity_logs", "DELETE FROM activity_logs WHERE tenant_id = :tenant"),
    ("notifications", "DELETE FROM notifications WHERE tenant_id = :tenant"),
    (
        "cash_out_notes",
        "DELETE FROM cash_out_notes WHERE cash_out_id IN "
        "(SELECT id FROM cash_outs WHERE tenant_id = :tenant)",
    ),
    (
        "cash_out_line_splits",
        "DELETE FROM cash_out_line_splits WHERE cash_out_line_item_id IN "
        "(SELECT id FROM cash_out_line_items WHERE cash_out_id IN "
        "(SELECT id FROM cash_outs WHERE tenant_id = :tenant))",
    ),
    ("cash_outs", "DELETE FROM cash_outs WHERE tenant_id = :tenant"),
    ("transfers", "DELETE FROM transfers WHERE tenant_id = :tenant"),
    ("settlement_batches", "DELETE FROM settlement_batches WHERE tenant_id = :tenant"),
    ("recurring_cash_outs", "DELETE FROM recurring_cash_outs WHERE tenant_id = :tenant"),
    ("bank_configs", "DELETE FROM bank_configs WHERE tenant_id = :tenant"),
    ("events", "DELETE FROM events WHERE tenant_id = :tenant"),
)


async def cleanup_scenario_tenant(seed: SeededTenant) -> None:
    """Remove the seeded tenant and everything under it."""
    async with async_session_maker() as db:
        for table, statement in _CHILD_TABLES:
            # A savepoint per table: a table that does not exist (or a
            # column that is gone) must not roll back the deletes that
            # already succeeded.
            try:
                async with db.begin_nested():
                    await db.execute(
                        text(statement),
                        _uuid_params({"tenant": uuid.UUID(seed.tenant_id)}, db.bind.dialect.name),
                    )
            except Exception as exc:  # noqa: BLE001
                print(f"[cleanup] skipped {table}: {exc}")
        try:
            await db.execute(
                text("DELETE FROM tenant_members WHERE tenant_id = :tenant"),
                _uuid_params({"tenant": uuid.UUID(seed.tenant_id)}, db.bind.dialect.name),
            )
            await db.execute(
                text("DELETE FROM tenants WHERE id = :tenant"),
                _uuid_params({"tenant": uuid.UUID(seed.tenant_id)}, db.bind.dialect.name),
            )
            await db.execute(
                text("DELETE FROM users WHERE id = :user"),
                _uuid_params({"user": uuid.UUID(seed.user_id)}, db.bind.dialect.name),
            )
            await db.commit()
        except Exception as exc:  # noqa: BLE001
            await db.rollback()
            print(f"[cleanup] tenant rows: {exc}")
