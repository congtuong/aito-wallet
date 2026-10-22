"""Measure the real end-to-end latency of the chat path (AG-UI).

Drives the same endpoint the frontend uses (POST /agui on the agents
service) with a real JWT and a real tenant member, and reports:

- time to the first streamed event,
- time to the final event,
- the event types that arrived (so the number of LLM rounds and tool
  rounds is visible),
- the text the assistant produced.

Run inside the agents container:

    docker compose exec agents uv run python scripts/measure_chat_latency.py
"""

import asyncio
import json
import time
import uuid

import httpx
import jwt
from sqlalchemy import text

from app.config import settings
from app.database import async_session_maker

AGUI_URL = "http://localhost:8001/agui"

QUESTIONS = [
    "Liệt kê các thành viên trong nhóm.",
    "Ai đang nợ ai bao nhiêu?",
]


async def _owner_with_user(db):
    result = await db.execute(
        text(
            "SELECT tenant_id, id, user_id FROM tenant_members "
            "WHERE user_id IS NOT NULL AND role IN ('owner', 'admin') "
            "ORDER BY created_at ASC LIMIT 1"
        )
    )
    row = result.fetchone()
    if row is None:
        raise SystemExit("no owner/admin member with a linked user")
    return str(row[0]), str(row[1]), str(row[2])


def _run_input(thread_id: str, run_id: str, tenant_id: str, question: str):
    return {
        "threadId": thread_id,
        "runId": run_id,
        "state": {"tenant_id": tenant_id},
        "messages": [
            {
                "id": str(uuid.uuid4()),
                "role": "user",
                "content": question,
            }
        ],
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }


async def _drive(client: httpx.AsyncClient, headers, tenant_id, question, thread_id):
    body = _run_input(thread_id, str(uuid.uuid4()), tenant_id, question)
    started = time.perf_counter()
    first_event = None
    kinds: list[str] = []
    text_parts: list[str] = []

    async with client.stream(
        "POST", AGUI_URL, json=body, headers=headers, timeout=120.0
    ) as response:
        if response.status_code != 200:
            chunk = await response.aread()
            print(f"  HTTP {response.status_code}: {chunk[:300]!r}")
            return
        async for line in response.aiter_lines():
            if not line.startswith("data: "):
                continue
            now = time.perf_counter()
            if first_event is None:
                first_event = now - started
            payload = line[6:]
            try:
                event = json.loads(payload)
            except json.JSONDecodeError:
                continue
            kind = event.get("type", "?")
            kinds.append(kind)
            if kind in ("TOOL_CALL_START", "TOOL_CALL_RESULT") and "seen" not in locals():
                pass
            if kind == "TOOL_CALL_START":
                print("  TOOL_CALL_START payload:", json.dumps(event)[:300])
            message = event.get("delta")
            if isinstance(message, dict):
                if kind == "TEXT_MESSAGE_CONTENT" and message.get("content"):
                    text_parts.append(message["content"])
            elif isinstance(message, str) and kind == "TEXT_MESSAGE_CONTENT":
                text_parts.append(message)
            if kind == "RUN_ERROR":
                print(f"  RUN_ERROR: {str(event)[:400]}")

    total = time.perf_counter() - started
    print(f"  first event: {first_event:.2f}s" if first_event else "  no events")
    print(f"  total: {total:.2f}s")
    print(f"  events: {len(kinds)} -> {sorted(set(kinds))}")
    print(f"  tool events: {kinds.count('TOOL_CALL_START')}")
    print(f"  answer: {''.join(text_parts)[:300]}")


async def main() -> None:
    async with async_session_maker() as db:
        tenant_id, member_id, user_id = await _owner_with_user(db)

    token = jwt.encode(
        {"sub": user_id, "exp": int(time.time()) + 3600},
        settings.JWT_SECRET,
        algorithm="HS256",
    )
    headers = {"Authorization": f"Bearer {token}"}

    thread_id = f"measure-{uuid.uuid4()}"
    async with httpx.AsyncClient() as client:
        for index, question in enumerate(QUESTIONS):
            print(f"\n=== question {index + 1}: {question}")
            await _drive(client, headers, tenant_id, question, thread_id)


if __name__ == "__main__":
    asyncio.run(main())
