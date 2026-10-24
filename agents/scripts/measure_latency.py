"""Measure the real latency of a chat turn against the live stack.

Run inside the agents container:

    docker compose exec agents uv run python scripts/measure_latency.py

Prints, per scenario: wall-clock time, the run metrics (token counts and
the provider's own timing), the tools that were called, and how long the
tool call itself took. The first scenario includes the one-off setup
(MCP connect, skill load), the second one is the steady state.
"""

import asyncio
import time
import uuid

from sqlalchemy import text

from courtpay_agents.agent.factory import create_agent
from courtpay_agents.database import async_session_maker

SCENARIOS = [
    "How much money does each member owe right now? Give me a short summary.",
    "List the members of this group.",
]


async def _owner_member(db):
    # Raw SQL on purpose: the agents service keeps its own model classes,
    # and they are not always in sync with the live schema.
    result = await db.execute(
        text(
            "SELECT tenant_id, id FROM tenant_members "
            "WHERE role IN ('owner', 'admin') LIMIT 1"
        )
    )
    row = result.fetchone()
    if row is None:
        raise SystemExit("no owner/admin member in the database")
    return str(row[0]), str(row[1])


def _print_scenario(index: int, question: str, elapsed: float, result) -> None:
    """Print the metrics of one scenario run."""
    print(f"\n=== scenario {index + 1}: {question}")
    print(f"wall clock: {elapsed:.2f}s")
    metrics = getattr(result, "metrics", None)
    if metrics:
        print(f"metrics: {metrics}")
    for tool in getattr(result, "tools", None) or []:
        name = getattr(tool, "tool_name", "?")
        tool_time = getattr(tool, "elapsed_time", None)
        print(f"tool: {name} ({tool_time}s)")
    content = getattr(result, "content", "") or ""
    print(f"answer: {content[:400]}")


async def main() -> None:
    async with async_session_maker() as db:
        tenant_id, member_id = await _owner_member(db)

        for index, question in enumerate(SCENARIOS):
            agent = await create_agent(
                session_id=f"measure-{uuid.uuid4()}",
                tenant_id=tenant_id,
                member_id=member_id,
                db=db,
            )
            started = time.perf_counter()
            result = await agent.arun(question)
            elapsed = time.perf_counter() - started

            _print_scenario(index, question, elapsed, result)


if __name__ == "__main__":
    asyncio.run(main())
