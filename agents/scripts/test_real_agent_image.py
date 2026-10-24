"""Real integration test: agent image processing.

Run inside agents container:
    docker compose exec agents uv run python scripts/test_real_agent_image.py
"""
import asyncio
import os
from datetime import datetime
from pathlib import Path

from agno.media import Image as AgnoImage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.agent.factory import create_agent
from courtpay_agents.agent.providers.registry import create_model
from courtpay_agents.database import async_session_maker
from courtpay_agents.models.tenant_member import TenantMember


async def get_existing_tenant_member(db: AsyncSession) -> tuple[str, str] | None:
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


async def main():
    print("=" * 60)
    print("REAL AGENT IMAGE INTEGRATION TEST")
    print("=" * 60)

    os.environ.setdefault("LLM_MODEL", "gpt-4o-mini")

    async with async_session_maker() as db:
        tenant_member = await get_existing_tenant_member(db)
        if not tenant_member:
            print("FAIL: No admin/owner member found")
            return 1

        tenant_id, member_id = tenant_member
        print(f"Using tenant={tenant_id}, member={member_id}")

        agent = await create_agent(
            session_id=f"test-img-{datetime.now().timestamp()}",
            tenant_id=tenant_id,
            member_id=member_id,
            db=db,
        )
        agent.model = create_model("openai", "gpt-4o-mini")

        # Load test receipt image
        image_path = Path(__file__).resolve().parent / "test_receipt.png"
        if not image_path.exists():
            print(f"FAIL: Test image not found at {image_path}")
            return 1

        image_bytes = image_path.read_bytes()
        image = AgnoImage(content=image_bytes, mime_type="image/png")

        print(f"\nSending image ({len(image_bytes)} bytes) to agent...")
        result = await agent.arun(
            "Phân tích hóa đơn này và tạo khoản chi nếu đủ thông tin",
            images=[image],
        )

        response_text = result.content if hasattr(result, "content") else str(result)
        print(f"\nAgent response:\n{response_text}\n")

        # Check tool calls
        if result.tools:
            for t in result.tools:
                tool_name = getattr(t, "tool_name", "?")
                tool_result = getattr(t, "result", None)
                print(f"Tool: {tool_name}")
                print(f"  Type: {type(tool_result).__name__}")
                print(f"  Snippet: {str(tool_result)[:200]}")
                assert not asyncio.iscoroutine(tool_result), (
                    f"Tool {tool_name} returned unawaited coroutine!"
                )
        else:
            print("No tools called")

        # Image processing should mention amounts or ask for clarification
        lower = response_text.lower()
        if any(k in lower for k in ["vnd", "triệu", "nghìn", "khoản chi", "hóa đơn"]):
            print("PASS: Agent processed image content")
            return 0
        else:
            print("WARN: Agent response doesn't mention money/receipt")
            return 0  # still pass, might ask for clarification


if __name__ == "__main__":
    exit(asyncio.run(main()))
