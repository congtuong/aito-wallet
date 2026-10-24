"""Real integration test: agent -> MCP -> DB.

Run inside agents container:
    docker compose exec agents uv run python scripts/test_real_agent.py
"""
import asyncio
import os
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.agent.factory import create_agent
from courtpay_agents.agent.providers.registry import create_model
from courtpay_agents.database import async_session_maker
from courtpay_agents.models.tenant_member import TenantMember


TEST_MEMBER_NAME = f"TestAgent-{datetime.now().strftime('%H%M%S')}"


async def get_existing_tenant_member(db: AsyncSession) -> tuple[str, str] | None:
    """Find an admin/owner member to use for testing."""
    stmt = (
        select(TenantMember)
        .where(TenantMember.role.in_(["owner", "admin"]))
        .limit(1)
    )
    result = await db.execute(stmt)
    member = result.scalar_one_or_none()
    if member:
        return str(member.tenant_id), str(member.id)
    return None


async def member_exists(db: AsyncSession, tenant_id: str, name: str) -> bool:
    tid = uuid.UUID(tenant_id)
    stmt = select(TenantMember).where(
        TenantMember.tenant_id == tid,
        TenantMember.name == name,
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none() is not None


async def delete_member(db: AsyncSession, tenant_id: str, name: str) -> None:
    tid = uuid.UUID(tenant_id)
    stmt = select(TenantMember).where(
        TenantMember.tenant_id == tid,
        TenantMember.name == name,
    )
    result = await db.execute(stmt)
    member = result.scalar_one_or_none()
    if member:
        await db.delete(member)
        await db.commit()


async def main():
    print("=" * 60)
    print("REAL AGENT INTEGRATION TEST")
    print("=" * 60)

    # Override to cheaper model for testing
    os.environ.setdefault("LLM_MODEL", "gpt-4o-mini")

    async with async_session_maker() as db:
        tenant_member = await get_existing_tenant_member(db)
        if not tenant_member:
            print("FAIL: No admin/owner member found in DB")
            return 1

        tenant_id, member_id = tenant_member
        print(f"Using tenant={tenant_id}, member={member_id}")

        # Clean up any stale test member
        await delete_member(db, tenant_id, TEST_MEMBER_NAME)

        # --- Test 1: list_members ---
        print("\n--- Test 1: list members ---")
        agent = await create_agent(
            session_id=f"test-session-{datetime.now().timestamp()}",
            tenant_id=tenant_id,
            member_id=member_id,
            db=db,
        )

        # Override model to mini for cost savings
        agent.model = create_model("openai", "gpt-4o-mini")

        result = await agent.arun("list members")
        response_text = result.content if hasattr(result, "content") else str(result)
        print(f"Agent response:\n{response_text}\n")

        # Verify tool actually ran (result should not be a coroutine)
        if result.tools:
            for t in result.tools:
                tool_name = getattr(t, "tool_name", "?")
                tool_result = getattr(t, "result", None)
                print(f"Tool called: {tool_name}")
                print(f"  Result type: {type(tool_result).__name__}")
                print(f"  Result snippet: {str(tool_result)[:200]}")
                assert not asyncio.iscoroutine(tool_result), (
                    f"Tool {tool_name} returned unawaited coroutine!"
                )
        else:
            print("Warning: No tool calls captured in result")

        # --- Test 2: add_member ---
        print("\n--- Test 2: add member ---")
        before = await member_exists(db, tenant_id, TEST_MEMBER_NAME)
        print(f"Member exists before: {before}")
        assert not before, f"Test member {TEST_MEMBER_NAME} already exists!"

        result2 = await agent.arun(f"add member {TEST_MEMBER_NAME}")
        response_text2 = result2.content if hasattr(result2, "content") else str(result2)
        print(f"Agent response:\n{response_text2}\n")

        if result2.tools:
            for t in result2.tools:
                tool_name = getattr(t, "tool_name", "?")
                tool_result = getattr(t, "result", None)
                print(f"Tool called: {tool_name}")
                print(f"  Result type: {type(tool_result).__name__}")
                print(f"  Result snippet: {str(tool_result)[:200]}")
                assert not asyncio.iscoroutine(tool_result), (
                    f"Tool {tool_name} returned unawaited coroutine!"
                )
        else:
            print("Warning: No tool calls captured in result")

        # Verify DB state
        after = await member_exists(db, tenant_id, TEST_MEMBER_NAME)
        print(f"Member exists after: {after}")

        if after:
            print("PASS: Member was actually created in database")
            # Clean up
            await delete_member(db, tenant_id, TEST_MEMBER_NAME)
            print("Cleaned up test member")
            return 0
        else:
            print("FAIL: Member was NOT created in database")
            return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
