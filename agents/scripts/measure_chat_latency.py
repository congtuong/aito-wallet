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

from courtpay_agents.config import settings
from courtpay_agents.database import async_session_maker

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


def _dict_delta_text(kind: str, message: dict) -> list[str]:
    """The text carried by a dict-shaped delta, if any."""
    if kind != "TEXT_MESSAGE_CONTENT":
        return []
    if not message.get("content"):
        return []
    return [message["content"]]


def _str_delta_text(kind: str, message: str) -> list[str]:
    """The text carried by a string-shaped delta, if any."""
    if kind != "TEXT_MESSAGE_CONTENT":
        return []
    return [message]


def _delta_text(kind: str, message) -> list[str]:
    """The assistant text carried by one event delta."""
    if isinstance(message, dict):
        return _dict_delta_text(kind, message)
    if isinstance(message, str):
        return _str_delta_text(kind, message)
    return []


def _record_event(event: dict, kinds: list[str], text_parts: list[str]) -> None:
    """Bookkeeping and printing for one streamed AG-UI event."""
    kind = event.get("type", "?")
    kinds.append(kind)
    if kind in ("TOOL_CALL_START", "TOOL_CALL_RESULT") and "seen" not in locals():
        pass
    if kind == "TOOL_CALL_START":
        print("  TOOL_CALL_START payload:", json.dumps(event)[:300])
    text_parts.extend(_delta_text(kind, event.get("delta")))
    if kind == "RUN_ERROR":
        print(f"  RUN_ERROR: {str(event)[:400]}")


def _print_summary(started: float, first_event: float | None, kinds: list[str], text_parts: list[str]) -> None:
    """The timing summary printed after the stream ended."""
    total = time.perf_counter() - started
    print(f"  first event: {first_event:.2f}s" if first_event else "  no events")
    print(f"  total: {total:.2f}s")
    print(f"  events: {len(kinds)} -> {sorted(set(kinds))}")
    print(f"  tool events: {kinds.count('TOOL_CALL_START')}")
    print(f"  answer: {''.join(text_parts)[:300]}")


def _parse_event(payload: str) -> dict | None:
    """The decoded event, or None when the payload is not valid JSON."""
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return None


async def _consume_stream(response, started: float, kinds: list[str], text_parts: list[str]) -> float | None:
    """Read the SSE stream; returns the delay until the first event."""
    first_event = None
    async for line in response.aiter_lines():
        if not line.startswith("data: "):
            continue
        now = time.perf_counter()
        if first_event is None:
            first_event = now - started
        event = _parse_event(line[6:])
        if event is None:
            continue
        _record_event(event, kinds, text_parts)
    return first_event


async def _drive(client: httpx.AsyncClient, headers, tenant_id, question, thread_id):
    body = _run_input(thread_id, str(uuid.uuid4()), tenant_id, question)
    started = time.perf_counter()
    kinds: list[str] = []
    text_parts: list[str] = []

    async with client.stream(
        "POST", AGUI_URL, json=body, headers=headers, timeout=120.0
    ) as response:
        if response.status_code != 200:
            chunk = await response.aread()
            print(f"  HTTP {response.status_code}: {chunk[:300]!r}")
            return
        first_event = await _consume_stream(response, started, kinds, text_parts)

    _print_summary(started, first_event, kinds, text_parts)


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
