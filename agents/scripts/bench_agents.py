# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""Side-by-side benchmark: code-routed single agent vs route-mode team.

Runs the same read-only turns through both factories and reports latency,
tokens, which tools ran, and which module answered.

    docker compose -f docker-compose.dev.yml exec -T \
        -e BENCH_USER_ID=... -e BENCH_TENANT_ID=... agents \
        bash -lc 'cd /app && PYTHONPATH=/app .venv/bin/python scripts/bench_agents.py'

Grading rules:

- ``expected_tools`` is the business truth, written by hand per turn. The
  code router's own answer is *not* the oracle — grading B against A's
  decision would make A right by construction.
- A turn counts only when a non-delegation tool ran without an error and
  the answer is a real sentence. A provider failure is reported as
  ``provider`` and excluded from the score, never counted as a wrong pick.
- Both arms are restricted to tools that cannot write data: a prompt is
  not an access control, the allowlist is.

Nothing is persisted: agno ``db`` is off for the team, and the agent's
session ids are prefixed ``bench-a-`` so their rows can be deleted.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import uuid
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from agno.run.agent import RunOutput

from courtpay_agents.agent.factory import create_agent
from courtpay_agents.agent.routing import (
    READ_ONLY_TOOLS,
    Route,
    route_message,
)
from courtpay_agents.agent.team_factory import create_team
from courtpay_agents.database import get_db

# Identity comes from the environment: this script is reusable, so no real
# member ids live in it. It spends that user's own model key.
USER_ID = os.environ.get("BENCH_USER_ID", "")
TENANT_ID = os.environ.get("BENCH_TENANT_ID", "")
MEMBER_ID = os.environ.get("BENCH_MEMBER_ID", USER_ID)
CHECKPOINT = Path(os.environ.get("BENCH_CHECKPOINT", "/tmp/bench_results.json"))
ATTEMPTS = int(os.environ.get("BENCH_ATTEMPTS", "2"))

# Both arms are restricted to tools that cannot change data.
READ_ONLY = frozenset(READ_ONLY_TOOLS)

PROVIDER_MARKERS = ("litellm.", "ServiceUnavailableError", "APIConnectionError")
DELEGATION_TOOL = "delegate_task_to_member"


@dataclass(frozen=True)
class Turn:
    prompt: str
    # Business truth: any of these tools proves the right data was fetched.
    expected_tools: tuple[str, ...]
    # A cross-module request needs one hit from every group; without this a
    # leader that answers half the question scores the same as a full answer.
    required_groups: tuple[tuple[str, ...], ...] = ()


TURNS: tuple[Turn, ...] = (
    Turn("Danh sách thành viên nhóm mình", ("list_members",)),
    Turn(
        "Công nợ hiện tại của nhóm thế nào?",
        (
            "get_pairwise_debts",
            "get_open_transfers_by_status",
            "get_my_debts_by_creditor",
        ),
    ),
    Turn("Tổng chi tháng này bao nhiêu?", ("get_summary", "get_monthly_report")),
    Turn("Sự kiện sắp tới là gì?", ("list_events",)),
    Turn("Các khoản định kỳ đang bật?", ("list_recurring",)),
    Turn(
        "Khoản chi gần nhất gồm những gì?",
        ("list_expenses", "get_expense_detail"),
    ),
    Turn(
        "Ai nợ ai nhiều nhất?",
        ("get_pairwise_debts", "get_my_debts_by_creditor"),
    ),
    Turn("Số dư của mình hiện tại?", ("get_balance",)),
    Turn(
        "Tôi nợ ai nhiều nhất, và khoản chi gần nhất của nhóm gồm những gì?",
        ("get_pairwise_debts", "get_my_debts_by_creditor", "list_expenses"),
        required_groups=(
            ("get_pairwise_debts", "get_my_debts_by_creditor"),
            ("list_expenses", "get_expense_detail"),
        ),
    ),
    Turn(
        "Sự kiện sắp tới và các khoản định kỳ đang bật?",
        ("list_events", "list_recurring"),
        required_groups=(("list_events",), ("list_recurring",)),
    ),
)


@dataclass
class Arm:
    ms: int
    tokens: int
    tools: list[str]
    errors: list[str]
    answer: str
    member: str | None = None

    @property
    def provider_failed(self) -> bool:
        blob = " ".join(self.errors) + " " + self.answer
        return any(marker in blob for marker in PROVIDER_MARKERS)

    @property
    def answered(self) -> bool:
        text = self.answer.strip()
        return bool(text) and not self.provider_failed

    def outcome(self, turn: Turn) -> str:
        """ok | provider | no-tool | wrong-tool | bad-answer."""
        if self.provider_failed:
            return "provider"
        if not self.answered:
            return "bad-answer"
        used = [t for t in self.tools if t != DELEGATION_TOOL]
        if not used:
            return "no-tool"
        if not set(used) & set(turn.expected_tools):
            return "wrong-tool"
        for group in turn.required_groups:
            if not set(used) & set(group):
                return "partial"
        return "ok"


def _tools(run_output) -> tuple[list[str], list[str]]:
    """Successful tool names and the failures, kept apart.

    A tool that ran and failed proves nothing about the pick, so it never
    counts towards ``expected_tools``; it is reported as an error instead.
    """
    names: list[str] = []
    errors: list[str] = []
    for call in run_output.tools or []:
        if not call.tool_name:
            continue
        failed = call.tool_call_error or (
            isinstance(call.result, str) and '"success": false' in call.result
        )
        if failed:
            errors.append(f"{call.tool_name}: {str(call.result)[:80]}")
        else:
            names.append(call.tool_name)
    return names, errors


def _tokens(run_output) -> int:
    metrics = getattr(run_output, "metrics", None)
    return int(getattr(metrics, "total_tokens", 0) or 0)


def _read_only_route(turn: str) -> Route:
    """The code route, narrowed to tools that cannot write."""
    routed = route_message(turn)
    tools = tuple(t for t in routed.tools if t in READ_ONLY) or READ_ONLY_TOOLS
    return Route(
        module=routed.module,
        tools=tools,
        rules=routed.rules,
        confidence=routed.confidence,
    )


async def _retry(run, turn: str, index: int) -> Arm:
    """Run one arm, retrying only on a provider failure (not on a bad pick).

    ``BENCH_ATTEMPTS`` caps this hard: an outage must not turn into a paid
    retry loop.
    """
    arm = await run(turn, index)
    for _ in range(max(0, ATTEMPTS - 1)):
        if not arm.provider_failed:
            break
        await asyncio.sleep(10)
        arm = await run(turn, index)
    return arm


async def _run_agent(turn: str, index: int) -> Arm:
    async for db in get_db():
        agent = await create_agent(
            session_id=f"bench-a-{uuid.uuid4().hex[:8]}",
            tenant_id=TENANT_ID,
            member_id=MEMBER_ID,
            db=db,
            user_id=USER_ID,
            route=_read_only_route(turn),
            user_message=turn,
            post_hooks=[],
        )
        break
    started = time.perf_counter()
    output: RunOutput = await agent.arun(turn)
    elapsed = time.perf_counter() - started
    tools, errors = _tools(output)
    if output.content is None:
        errors.append("empty run output")
    return Arm(
        ms=round(elapsed * 1000),
        tokens=_tokens(output),
        tools=tools,
        errors=errors,
        answer=(output.content or "").strip(),
    )


async def _run_team(turn: str, index: int) -> Arm:
    async for db in get_db():
        team = await create_team(
            session_id=f"bench-b-{uuid.uuid4().hex[:8]}",
            tenant_id=TENANT_ID,
            member_id=MEMBER_ID,
            db=db,
            user_id=USER_ID,
            allow_tools=READ_ONLY_TOOLS,
        )
        break
    started = time.perf_counter()
    output = await team.arun(turn)
    elapsed = time.perf_counter() - started

    members = getattr(output, "member_responses", None) or []
    tools: list[str] = []
    errors: list[str] = []
    for member in members:
        names, member_errors = _tools(member)
        tools.extend(names)
        errors.extend(member_errors)
    team_names, team_errors = _tools(output)
    tools.extend(team_names)
    errors.extend(team_errors)
    if output.content is None:
        errors.append("empty run output")

    chosen = [
        str(getattr(m, "agent_id", None) or getattr(m, "agent_name", None))
        for m in members
        if getattr(m, "agent_id", None) or getattr(m, "agent_name", None)
    ]
    return Arm(
        ms=round(elapsed * 1000),
        tokens=_tokens(output) + sum(_tokens(m) for m in members),
        tools=tools,
        errors=errors,
        answer=(output.content or "").strip(),
        member=",".join(chosen) or None,
    )


async def main() -> None:
    if not (USER_ID and TENANT_ID):
        sys.exit("set BENCH_USER_ID and BENCH_TENANT_ID (and BENCH_MEMBER_ID if it differs)")

    saved: dict[str, dict] = {}
    if CHECKPOINT.exists():
        saved = json.loads(CHECKPOINT.read_text())

    rows = []
    for index, turn in enumerate(TURNS):
        previous = saved.get(turn.prompt)
        if previous and previous["a"]["outcome"] != "provider" and previous["b"]["outcome"] != "provider":
            # The checkpoint stores the graded outcome next to the arm; only
            # the arm's own fields belong in the constructor.
            arm_fields = {f.name for f in fields(Arm)}
            agent = Arm(**{k: v for k, v in previous["a"].items() if k in arm_fields})
            team = Arm(**{k: v for k, v in previous["b"].items() if k in arm_fields})
            rows.append((turn, agent, team))
            print(f"[{index + 1}/{len(TURNS)}] {turn.prompt}  cached")
            continue

        agent = await _retry(_run_agent, turn.prompt, index)
        team = await _retry(_run_team, turn.prompt, index)
        rows.append((turn, agent, team))
        saved[turn.prompt] = {
            "a": {**asdict(agent), "outcome": agent.outcome(turn)},
            "b": {**asdict(team), "outcome": team.outcome(turn)},
        }
        CHECKPOINT.write_text(json.dumps(saved, ensure_ascii=False, indent=1))
        print(f"[{index + 1}/{len(TURNS)}] {turn.prompt}  A={agent.outcome(turn)} B={team.outcome(turn)}")

    print()
    print(f"allowlist: {len(READ_ONLY)} read-only tools, both arms")
    header = (
        f"{'turn':<42}{'A ms':>6}{'A tok':>7}{'A':>10}"
        f"{'B ms':>7}{'B tok':>7}{'B':>10}  B member"
    )
    print(header)
    print("-" * len(header))
    totals = {"A": [0, 0, 0], "B": [0, 0, 0]}
    scored = 0
    for turn, agent, team in rows:
        a_out, b_out = agent.outcome(turn), team.outcome(turn)
        # A turn is scored only when both arms produced a gradeable result:
        # a provider outage says nothing about either architecture.
        if a_out != "provider" and b_out != "provider":
            scored += 1
            totals["A"][2] += a_out == "ok"
            totals["B"][2] += b_out == "ok"
            totals["A"][0] += agent.ms
            totals["B"][0] += team.ms
            totals["A"][1] += agent.tokens
            totals["B"][1] += team.tokens
        print(
            f"{turn.prompt[:41]:<42}{agent.ms:>6}{agent.tokens:>7}{a_out:>10}"
            f"{team.ms:>7}{team.tokens:>7}{b_out:>10}  {team.member or '-'}"
        )
    print("-" * len(header))
    print(
        f"{'scored turns':<42}{scored:>6}  A ok={totals['A'][2]}"
        f"  B ok={totals['B'][2]}  (of {scored})"
    )
    if scored:
        print(
            f"{'mean':<42}{totals['A'][0] // scored:>6}{totals['A'][1] // scored:>7}"
            f"{'':>10}{totals['B'][0] // scored:>7}{totals['B'][1] // scored:>7}"
        )
    provider_failures = sum(
        1 for _turn, agent, team in rows if agent.outcome(_turn) == "provider" or team.outcome(_turn) == "provider"
    )
    print(f"provider failures: {provider_failures}/{len(rows)} turns excluded from scoring")

    print()
    for turn, agent, team in rows:
        print(f"A {turn.prompt[:40]:<41} tools={agent.tools} :: {agent.answer[:120]}")
        print(f"B {turn.prompt[:40]:<41} tools={team.tools} :: {team.answer[:120]}")
        print()

    if provider_failures:
        sys.exit(
            f"inconclusive: {provider_failures} of {len(rows)} turns hit a provider failure; "
            f"checkpoint kept at {CHECKPOINT}"
        )


if __name__ == "__main__":
    asyncio.run(main())
