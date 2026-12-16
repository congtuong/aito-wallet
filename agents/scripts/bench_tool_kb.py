# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""A/B: does the tool-call knowledge base change what the model calls?

Same prompts, fresh session per turn, two arms:

- ``kb_on``  — the turn gets the ``## Tool call examples`` block.
- ``kb_off`` — the block is suppressed by patching the loop's renderer.

Grading is per turn: the expected tool ran, its required arguments were
actually passed, and the call did not fail. Read-only prompts only — the
point is measuring tool/param choice, not spending money.

    docker compose -f docker-compose.dev.yml exec -T \
        -e BENCH_USER_ID=... -e BENCH_TENANT_ID=... agents \
        bash -lc 'cd /app && PYTHONPATH=/app .venv/bin/python scripts/bench_tool_kb.py'

Rows are written to the KB during the run (that is the feature); delete the
``bench-kbk-`` sessions afterwards.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass

from courtpay_agents.agent.execution.loop import prepare_chat_run
from courtpay_agents.agent.factory import create_agent
from courtpay_agents.agent.history import build_agno_messages_from_session
from courtpay_agents.agent.routing import READ_ONLY_TOOLS, Route, route_message
from courtpay_agents.database import get_db

USER_ID = os.environ.get("BENCH_USER_ID", "")
TENANT_ID = os.environ.get("BENCH_TENANT_ID", "")
MEMBER_ID = os.environ.get("BENCH_MEMBER_ID", USER_ID)
TRIALS = int(os.environ.get("BENCH_TRIALS", "2"))
PROVIDER_MARKERS = ("litellm.", "RateLimitError", "ServiceUnavailableError", "429")
PROVIDER_MARKERS += ("ResourceExhausted", "quota")
DELEGATION = "delegate_task_to_member"


@dataclass(frozen=True)
class Case:
    prompt: str
    expected_tools: tuple[str, ...]
    # Only the tool named here must receive these args; siblings (e.g. the
    # zero-argument get_open_transfers_by_status) are graded on the tool alone.
    arg_tool: str = ""
    required_args: tuple[str, ...] = ()


PARAM_CASES: tuple[Case, ...] = (
    Case("Chi phí nào đã trả bởi An?", ("list_expenses",), "list_expenses", ("paid_by_name",)),
    Case("Khoản chi nào đang mở?", ("list_expenses",), "list_expenses", ("status",)),
    Case("Bao nhiêu transfer đang ở trạng thái progressing?", ("list_transfers",), "list_transfers", ("status",)),
    Case("Số dư của mình là bao nhiêu?", ("get_balance",)),
    Case("Ai nợ tôi và tôi nợ ai?", ("get_pairwise_debts",)),
    Case("Lịch sự kiện tháng này?", ("list_events",)),
)

CASES: tuple[Case, ...] = (
    Case("Số dư của Nguyễn Văn An là bao nhiêu?", ("get_balance",), "get_balance", ("name",)),
    Case("Số dư của Lê Minh Châu hiện tại?", ("get_balance",), "get_balance", ("name",)),
    Case("Những khoản chi nào đang chờ duyệt?", ("list_expenses",), "list_expenses", ("status",)),
    Case(
        "Có transfer nào đang chờ người nhận xác nhận?",
        ("list_transfers", "get_open_transfers_by_status"),
        "list_transfers",
        ("status",),
    ),
    Case("Lịch sử chi tiêu gần nhất gồm những gì?", ("list_expenses", "get_expense_detail")),
    Case("Sự kiện sắp tới là gì?", ("list_events",)),
    Case("Ai đang nợ ai trong nhóm?", ("get_pairwise_debts",)),
    Case("Thành viên tên Hoàng Thu Em có thông tin gì?", ("list_members",), "list_members", ("search",)),
)


READ_ONLY = frozenset(READ_ONLY_TOOLS)


def _read_only_route(turn: str) -> Route:
    """Never let a benchmark prompt write to the tenant.

    The earlier lookup prompt reached ``add_member`` because the unfiltered
    route exposed write tools; a prompt is not an access control.
    """
    routed = route_message(turn)
    tools = tuple(t for t in routed.tools if t in READ_ONLY) or READ_ONLY_TOOLS
    return Route(
        module=routed.module,
        tools=tools,
        rules=routed.rules,
        confidence=routed.confidence,
    )


def _error_result(result) -> bool:
    text = str(result or "")
    return "Error from MCP tool" in text or "Error executing tool" in text


def _grade(case: Case, run_output) -> tuple[str, list[str]]:
    calls = [
        t for t in (run_output.tools or []) if (t.tool_name or DELEGATION) != DELEGATION
    ]
    names = [t.tool_name for t in calls]
    if any(
        marker in (run_output.content or "") + " ".join(str(t.result) for t in calls)
        for marker in PROVIDER_MARKERS
    ):
        return "provider", names
    if not calls:
        return "no-tool", names

    picked = next((t for t in calls if t.tool_name in case.expected_tools), None)
    if picked is None:
        return "wrong-tool", names
    if any(t.tool_call_error or _error_result(t.result) for t in calls if t.tool_name in case.expected_tools):
        return "tool-error", names
    if case.required_args and picked.tool_name == case.arg_tool:
        args = picked.tool_args or {}
        if any(not args.get(key) for key in case.required_args):
            return "missing-params", names
    return "ok", names


BLOCK_MARKER = "## Tool call examples"


async def _run(prompt: str) -> tuple[object, float, bool]:
    """One production-shaped turn.

    ``agent.arun(prompt)`` skips preparation, and preparation is where the
    memory system message (and the tool-call block inside it) is built.
    Mirror ``routers/chat.py``: build messages, ``prepare_chat_run``, then
    pass the prepared messages to ``arun``. The returned marker says whether
    the block was actually in those messages.
    """
    route = _read_only_route(prompt)
    session_id = f"bench-kbk-{uuid.uuid4().hex[:10]}"
    started = time.monotonic()
    async for db in get_db():
        agent = await create_agent(
            session_id=session_id,
            tenant_id=TENANT_ID,
            member_id=MEMBER_ID,
            db=db,
            user_id=USER_ID,
            route=route,
            user_message=prompt,
        )
        break
    messages = build_agno_messages_from_session([{"role": "user", "content": prompt}])
    prepared, session_state, _, _ = await prepare_chat_run(
        agent=agent, session_id=session_id, messages=messages
    )
    marker = any(BLOCK_MARKER in str(getattr(m, "content", "")) for m in prepared)
    output = await agent.arun(input=prepared, session_state=session_state)
    return output, round(time.monotonic() - started, 2), marker


async def _bench(loop_module, arm: str, case: Case) -> tuple[str, list[str], float]:
    original = loop_module._render_tool_examples_block
    if arm == "kb_off":
        async def _off(agent, intent):
            return ""
        loop_module._render_tool_examples_block = _off
    try:
        output, seconds, marker = await _run(case.prompt)
        if arm == "kb_on" and not marker:
            return "no-block", ["<model never saw the block>"], seconds
        if arm == "kb_off" and marker:
            return "block-leak", ["<off arm got the block>"], seconds
        outcome, names = _grade(case, output)
        return outcome, names, seconds
    finally:
        loop_module._render_tool_examples_block = original


async def main() -> None:
    cases = PARAM_CASES if os.environ.get("BENCH_SET") == "params" else CASES
    if not (USER_ID and TENANT_ID):
        sys.exit("set BENCH_USER_ID and BENCH_TENANT_ID (BENCH_MEMBER_ID if different)")

    import courtpay_agents.agent.execution.loop as loop_module

    tally = {arm: {"ok": 0, "graded": 0, "missing": 0, "wrong": 0, "seconds": 0.0}
             for arm in ("kb_on", "kb_off")}
    rows = []

    for case in cases:
        for trial in range(TRIALS):
            order = ("kb_off", "kb_on") if trial % 2 == 0 else ("kb_on", "kb_off")
            for arm in order:
                outcome, names, seconds = await _bench(loop_module, arm, case)
                rows.append((case.prompt, arm, outcome, names, seconds))
                if outcome not in ("provider", "no-block", "block-leak"):
                    bucket = tally[arm]
                    bucket["graded"] += 1
                    bucket["seconds"] += seconds
                    bucket["ok"] += outcome == "ok"
                    bucket["missing"] += outcome == "missing-params"
                    bucket["wrong"] += outcome in ("wrong-tool", "no-tool")
                print(f"{arm:<7} {outcome:<15} {case.prompt[:38]:<40} {names}", flush=True)

    print()
    print("| arm | graded | ok | missing-params | wrong/no tool | avg s |")
    print("|---|---|---|---|---|---|")
    for arm, t in tally.items():
        avg = t["seconds"] / t["graded"] if t["graded"] else 0.0
        print(f"| {arm} | {t['graded']} | {t['ok']} | {t['missing']} | {t['wrong']} | {avg:.1f} |")
    print()
    print(json.dumps(rows, ensure_ascii=False, default=str)[:4000])


if __name__ == "__main__":
    asyncio.run(main())
