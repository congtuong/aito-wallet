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

from app.config import settings
from app.database import async_session_maker

SCENARIO_MEMBERS = ("Alice", "Bob", "Cuong", "Dung")


@dataclass
class SeededTenant:
    tenant_id: str
    member_id: str
    user_id: str
    email: str
    member_names: tuple[str, ...]


async def _mcp_call(tool: str, arguments: dict, *, tenant_id: str, member_id: str) -> dict:
    """Call one MCP tool against the local MCP server."""
    from app.agent.tools.mcp_catalog import mcp_session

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


async def seed_scenario_tenant() -> SeededTenant:
    """Create a tenant with the fixture the scenarios expect."""
    prefix = uuid.uuid4().hex[:8]
    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    member_id = uuid.uuid4()
    email = f"sim-{prefix}@example.test"
    now = datetime.now(timezone.utc)

    async with async_session_maker() as db:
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
                    "name": "Sim Owner",
                    "verified": now,
                },
                db.bind.dialect.name,
            ),
        )
        await db.execute(
            text(
                "INSERT INTO tenant_members "
                "(id, tenant_id, user_id, name, phone, balance, role, joined_at, created_at, auth_version) "
                "VALUES (:id, :tenant, :user, :name, :phone, 0, 'owner', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0)"
            ),
            _uuid_params(
                {
                    "id": member_id,
                    "tenant": tenant_id,
                    "user": user_id,
                    "name": "Sim Owner",
                    "phone": f"+8490000{prefix[:6]}",
                },
                db.bind.dialect.name,
            ),
        )
        for index, name in enumerate(SCENARIO_MEMBERS):
            await db.execute(
                text(
                    "INSERT INTO tenant_members "
                    "(id, tenant_id, user_id, name, phone, balance, role, joined_at, created_at, auth_version) "
                    "VALUES (:id, :tenant, NULL, :name, :phone, 0, 'member', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0)"
                ),
                _uuid_params(
                    {
                        "id": uuid.uuid4(),
                        "tenant": tenant_id,
                        "name": name,
                        "phone": f"+8491000{prefix[:4]}{index:02d}",
                    },
                    db.bind.dialect.name,
                ),
            )
        await db.commit()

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
            "participant_names": list(SCENARIO_MEMBERS),
        },
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )
    transfer = await _safe_call(
        "create_transfer",
        {
            # Bob owes Alice — the scenarios settle the debts *of Alice*.
            "from_name": "Bob",
            "to_name": "Alice",
            "amount": 100000,
            "description": "seeded transfer",
            "created_by_name": "Sim Owner",
        },
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )
    if expense.get("is_error") or transfer.get("is_error"):
        # The seed is best-effort: the scenarios that need the fixture
        # will report the missing data themselves.
        print(f"[seed] expense={expense.get('text', '')[:200]}")
        print(f"[seed] transfer={transfer.get('text', '')[:200]}")

    return SeededTenant(
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        user_id=str(user_id),
        email=email,
        member_names=SCENARIO_MEMBERS,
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
