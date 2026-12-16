# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""Run the 100-sample eval through both architectures and compare.

Arm A is the production path: ``create_agent`` with the code route, then
``prepare_chat_run`` (history, memory block, execution state) and ``arun``
for every step of a sample. Arm B is the team as it would ship: route-mode
``Team`` reused across steps, no preparation layer exists for it. Both arms
are narrowed to read-only tools. A provider failure is reported and
excluded, never scored as a wrong pick.

    docker compose -f docker-compose.dev.yml exec -T \
        -e EVAL_USER_ID=... -e EVAL_TENANT_ID=... agents bash -lc \
        'cd /app && PYTHONPATH=/app .venv/bin/python -m courtpay_agents.arch_eval.runner'

Flags: ``--limit 10`` smoke, ``--category hard``, ``--arms a``,
``--summary`` to regrade a checkpoint offline, ``--out`` for the artifact.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from courtpay_agents.agent.execution.loop import prepare_chat_run
from courtpay_agents.agent.factory import create_agent
from courtpay_agents.agent.history import build_agno_messages_from_session
from courtpay_agents.agent.llm.model_factory import api_key_override
from courtpay_agents.agent.routing import READ_ONLY_TOOLS, Route, route_for_session
from courtpay_agents.agent.team_factory import create_team
from courtpay_agents.arch_eval.fixtures import load_fixtures
from courtpay_agents.arch_eval.grader import (
    SCORED_OUTCOMES,
    ArmResult,
    ToolCall,
    outcome,
)
from courtpay_agents.arch_eval.samples import Sample, build_samples
from courtpay_agents.database import get_db

READ_ONLY = frozenset(READ_ONLY_TOOLS)
# ``/app`` is the bind-mounted checkout, so a checkpoint here survives a
# container recreate (docker compose up after an env change). ``/tmp`` does not.
DEFAULT_CHECKPOINT = Path("/app/data/arch_eval/eval.json")


def _read_only_route(turn: str, session_key: str) -> Route:
    """Production routing, then narrowed to read-only tools.

    ``route_for_session`` carries the previous module on an unmatched
    follow-up ("Còn tháng trước thì sao?"); the stateless ``route_message``
    would fall back to the whole read-only catalogue instead.
    """
    routed = route_for_session(session_key, turn)
    tools = tuple(t for t in routed.tools if t in READ_ONLY) or READ_ONLY_TOOLS
    return Route(
        module=routed.module, tools=tools, rules=routed.rules, confidence=routed.confidence
    )


def _calls(run_output) -> list[ToolCall]:
    calls = []
    for call in getattr(run_output, "tools", None) or []:
        if not call.tool_name:
            continue
        result = getattr(call, "result", None)
        failed = bool(getattr(call, "tool_call_error", False)) or (
            isinstance(result, str)
            and ("Error from MCP tool" in result or '"success": false' in result)
        )
        calls.append(
            ToolCall(
                name=call.tool_name,
                args=dict(getattr(call, "tool_args", None) or {}),
                failed=failed,
                error=str(result)[:200] if failed else "",
            )
        )
    return calls


def _tokens(run_output) -> int:
    metrics = getattr(run_output, "metrics", None)
    return int(getattr(metrics, "total_tokens", 0) or 0)


def _text(run_output) -> str:
    content = getattr(run_output, "content", None)
    return content if isinstance(content, str) else str(content or "")


async def _run_agent(sample: Sample, user_id: str, tenant_id: str, member_id: str) -> list[ArmResult]:
    """One production chat request per step.

    ``routers/chat.py`` routes the current message and builds a fresh agent
    for it, so the tool set follows the conversation: an event question
    followed by a debt question gets the debt tools. Freezing step-1's route
    would deny the follow-up its own module.
    """
    session_id = f"eval-a-{uuid.uuid4().hex[:10]}"
    history: list[dict] = []
    results: list[ArmResult] = []

    for step in sample.steps:
        history.append({"role": "user", "content": step.prompt})
        started = time.perf_counter()
        try:
            async for db in get_db():
                agent = await create_agent(
                    session_id=session_id,
                    tenant_id=tenant_id,
                    member_id=member_id,
                    db=db,
                    user_id=user_id,
                    route=_read_only_route(step.prompt, session_id),
                    user_message=step.prompt,
                    post_hooks=[],
                )
                break
            messages = build_agno_messages_from_session(history)
            prepared, session_state, _, _ = await prepare_chat_run(
                agent=agent, session_id=session_id, messages=messages
            )
            output = await agent.arun(input=prepared, session_state=session_state)
        except Exception as error:  # noqa: BLE001 - a failed sample, not a crash
            results.append(
                ArmResult(
                    ms=int((time.perf_counter() - started) * 1000),
                    error=f"{type(error).__name__}: {error}",
                )
            )
            break
        answer = _text(output)
        history.append({"role": "assistant", "content": answer})
        results.append(
            ArmResult(
                ms=int((time.perf_counter() - started) * 1000),
                tokens=_tokens(output),
                calls=_calls(output),
                answer=answer,
            )
        )
    while len(results) < len(sample.steps):
        results.append(ArmResult(error="not run: the previous step failed"))
    return results


async def _run_team(sample: Sample, user_id: str, tenant_id: str, member_id: str) -> list[ArmResult]:
    try:
        async for db in get_db():
            team = await create_team(
                session_id=f"eval-b-{uuid.uuid4().hex[:10]}",
                tenant_id=tenant_id,
                member_id=member_id,
                db=db,
                user_id=user_id,
                allow_tools=READ_ONLY_TOOLS,
            )
            break
    except Exception as error:  # noqa: BLE001 - a failed sample, not a crash
        return [
            ArmResult(error=f"{type(error).__name__}: {error}") for _ in sample.steps
        ]

    results: list[ArmResult] = []
    history: list[dict] = []
    for step in sample.steps:
        history.append({"role": "user", "content": step.prompt})
        started = time.perf_counter()
        try:
            # The team factory sets add_history_to_context=False, so the
            # caller supplies the transcript — exactly what chat.py does for
            # the single agent. Without it a follow-up has no referent.
            output = await team.arun(input=build_agno_messages_from_session(history))
        except Exception as error:  # noqa: BLE001 - a failed sample, not a crash
            results.append(
                ArmResult(
                    ms=int((time.perf_counter() - started) * 1000),
                    error=f"{type(error).__name__}: {error}",
                )
            )
            break

        members = getattr(output, "member_responses", None) or []
        calls = [*_calls(output)]
        tokens = _tokens(output)
        picked: list[str] = []
        for member in members:
            calls.extend(_calls(member))
            tokens += _tokens(member)
            name = str(getattr(member, "agent_name", None) or getattr(member, "agent_id", None) or "")
            if name:
                picked.append(name)
        answer = _text(output)
        history.append({"role": "assistant", "content": answer})
        results.append(
            ArmResult(
                ms=int((time.perf_counter() - started) * 1000),
                tokens=tokens,
                calls=calls,
                answer=answer,
                member=",".join(picked) or None,
            )
        )
    while len(results) < len(sample.steps):
        results.append(ArmResult(error="not run: the previous step failed"))
    return results


def _provider(results: list[ArmResult]) -> bool:
    return any(result.provider_failed for result in results)


DAILY_QUOTA = "GenerateRequestsPerDayPerProjectPerModel"
MINUTE_QUOTA = "GenerateRequestsPerMinute"


def _retry_delay(results: list[ArmResult]) -> int | None:
    """Seconds the provider asked us to wait, when it said how long."""
    for item in results:
        for chunk in (item.error, item.answer):
            index = chunk.find('"retryDelay": "')
            if index < 0:
                continue
            digits = chunk[index + 15 :].split("s", 1)[0]
            if digits.isdigit():
                return int(digits)
    return None


def _quota_kind(results: list[ArmResult]) -> str:
    text = " ".join(item.error + item.answer for item in results)
    if DAILY_QUOTA in text:
        return "daily"
    if "RateLimitError" in text or MINUTE_QUOTA in text:
        return "minute"
    return ""


def _progress_marks(
    sample: Sample, results: dict[str, list[ArmResult]], arms: list[str]
) -> str:
    """One ``arm=outcome`` pair per arm that actually ran.

    A daily quota can stop a sample after its first arm; the progress line
    must not assume the other arm exists.
    """
    return " ".join(
        f"{arm}={outcome(sample, results[arm])}" for arm in arms if arm in results
    )


def _repeat_samples(samples: list[Sample], repeat: int) -> list[Sample]:
    """One fresh attempt per round, each with its own checkpoint identity.

    Repeats measure how much a per-sample result moves on its own; they are
    not a rerun of a cached row, so every round gets a distinct id.
    """
    if repeat <= 1:
        return samples
    return [
        Sample(id=f"{sample.id}~r{round_}", category=sample.category, steps=sample.steps, notes=sample.notes)
        for round_ in range(1, repeat + 1)
        for sample in samples
    ]


def _meta_snapshot(fixtures, tenant: str) -> dict:
    """What a comparison needs to know about the run that filled a checkpoint."""
    return {
        "tenant": tenant,
        "fixtures": fixtures.fingerprint(),
        "attempts": _BUDGET.used,
    }


def _fixtures_drift(saved: dict, current: dict) -> str:
    """A warning when a checkpoint was filled from different tenant data."""
    old = (saved.get("_meta") or {}).get("fixtures")
    if old and old != current["fixtures"]:
        return (
            f"checkpoint fixtures {old} != current {current['fixtures']}: "
            "before/after rows are not comparable"
        )
    return ""


def _quota_note(results: list[ArmResult]) -> str:
    """The provider's own limit/retry sentence, for the run log."""
    for item in results:
        text = item.error + item.answer
        if "limit:" in text and "retry in" in text:
            limit = text.split("limit:", 1)[1].split(",", 1)[0].strip()
            retry = text.split("retry in", 1)[1].split(".", 1)[0].strip()
            return f"limit {limit}, retry in {retry}"
    return ""


def _stops_dispatch(results: list[ArmResult]) -> bool:
    """A daily quota will not refill inside a run: stop spending calls."""
    return _quota_kind(results) == "daily"


STORED_KEY = "stored"


def eval_keys() -> list[str | None]:
    """Provider keys the harness may rotate until every key is spent.

    ``EVAL_GEMINI_KEYS`` is a harness credential list, never a chat fallback:
    with it unset the run uses the user's single BYOK key as before. The token
    ``stored`` means "the saved BYOK key", so a list can mix both without
    copying the stored value into the environment.
    """
    raw = os.environ.get("EVAL_GEMINI_KEYS") or os.environ.get("GEMINI_API_KEYS") or ""
    keys: list[str | None] = []
    for item in raw.split(","):
        item = item.strip()
        if item:
            keys.append(None if item.lower() == STORED_KEY else item)
    return keys


class _BudgetStop(Exception):
    """The attempt budget is spent: stop dispatching, keep what is cached."""


@dataclass
class AttemptBudget:
    """Arm attempts this process may dispatch.

    One attempt is one ``run(sample, ...)`` call: all the steps of a journey
    inside it, plus whatever tool rounds the model makes. The provider counts
    requests, so this is a dispatch budget, not a request count - it can only
    bound spending between attempts, never inside one.
    """

    limit: int = 0
    used: int = 0

    def reserve(self) -> None:
        if self.limit and self.used >= self.limit:
            raise _BudgetStop
        self.used += 1


_BUDGET = AttemptBudget()


async def _with_retry(
    run,
    sample: Sample,
    args,
    attempts: int,
    keys: list[str | None] | None = None,
    budget: AttemptBudget | None = None,
) -> list[ArmResult]:
    """Run one arm, rotating keys while any key still has quota.

    A minute quota sleeps for the provider's own ``retryDelay``; a daily one
    switches to the next key instead of waiting out a window that will not
    refill inside the run. Only when every key is spent does the daily quota
    reach ``_stops_dispatch``.
    """
    keys = keys or []
    key = keys[0] if keys else None
    slot = 0 if keys else None
    tried = {key}
    tries = max(attempts, len(keys), 1)
    results: list[ArmResult] = []
    budget = budget or _BUDGET
    for attempt in range(tries):
        # Reserve every dispatch, retries and key rotations included. A spent
        # budget on a retry just ends the arm with what it already has; on the
        # first attempt it reaches the caller, which stops the run.
        try:
            budget.reserve()
        except _BudgetStop:
            if attempt == 0:
                raise
            break
        with api_key_override(key):
            results = await run(sample, *args)
        if not _provider(results):
            break
        kind = _quota_kind(results)
        index = next((i for i, item in enumerate(keys) if item not in tried), None)
        if index is not None and kind:
            # Name the exhausted slot, never the key: a run log must not leak
            # a secret, and must blame the key that failed, not its successor.
            print(
                f"key #{slot + 1} hit {kind} quota, rotating",
                flush=True,
            )
            key = keys[index]
            slot = index
            tried.add(key)
            continue
        if kind == "daily" or attempt + 1 == tries:
            break
        await asyncio.sleep(min(_retry_delay(results) or 8, 65))
    return results


def _print_table(rows: list[tuple[Sample, dict[str, list[ArmResult]]]], arms: list[str]) -> None:
    by_category: dict[str, dict[str, list[tuple[str, list[ArmResult]]]]] = {}
    for sample, results in rows:
        slot = by_category.setdefault(sample.category, {arm: [] for arm in arms})
        for arm in arms:
            slot[arm].append((outcome(sample, results[arm]), results[arm]))

    header = f"{'category':<12}{'n':>4}  " + "  ".join(
        f"{arm}: ok/part/mean ms/mean tok" for arm in arms
    )
    print(header)
    print("-" * len(header))
    totals: dict[str, list[int]] = {arm: [0, 0, 0, 0, 0] for arm in arms}
    for category, slot in by_category.items():
        line = f"{category:<12}{len(slot[arms[0]]):>4}  "
        for arm in arms:
            graded = [(o, r) for o, r in slot[arm] if o in SCORED_OUTCOMES]
            graded_n = len(graded) or 1
            ok = sum(1 for o, _ in graded if o == "ok")
            partial = sum(1 for o, _ in graded if o == "partial")
            ms = sum(sum(r.ms for r in results) for _, results in graded) // graded_n
            tok = sum(sum(r.tokens for r in results) for _, results in graded) // graded_n
            line += f"{ok:>10}/{partial:<3} {ms:>6}ms {tok:>6}tok  "
            totals[arm][0] += ok
            totals[arm][1] += partial
            totals[arm][2] += len(graded)
            totals[arm][3] += sum(sum(r.ms for r in results) for _, results in graded)
            totals[arm][4] += sum(sum(r.tokens for r in results) for _, results in graded)
        print(line)

    print("-" * len(header))
    for arm in arms:
        ok, partial, graded, ms, tok = totals[arm]
        graded_n = graded or 1
        print(
            f"{arm}: ok={ok} partial={partial} scored={graded} "
            f"mean={ms // graded_n}ms {tok // graded_n}tok"
        )


def _restore(arm_results) -> list[ArmResult]:
    # An older runner stored one result per arm instead of a list; accept it
    # so a checkpoint written before journeys existed still resumes.
    if isinstance(arm_results, dict):
        arm_results = [arm_results]
    return [
        ArmResult(**{**item, "calls": [ToolCall(**c) for c in item.get("calls", [])]})
        for item in arm_results
        if isinstance(item, dict)
    ]


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", default=os.environ.get("EVAL_TENANT_ID", ""))
    parser.add_argument("--user", default=os.environ.get("EVAL_USER_ID", ""))
    parser.add_argument("--member", default=os.environ.get("EVAL_MEMBER_ID", ""))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="independent rounds of every selected sample (default 1); each "
        "round is a fresh session and its own checkpoint row",
    )
    parser.add_argument("--category", default="")
    parser.add_argument(
        "--only",
        default="",
        help="comma-separated sample ids to run (after --category/--limit)",
    )
    parser.add_argument("--arms", default="ab")
    parser.add_argument("--attempts", type=int, default=2)
    parser.add_argument(
        "--concurrency",
        type=int,
        default=2,
        help="samples in flight; checkpoint writes are serialized under a lock",
    )
    parser.add_argument("--out", default=str(DEFAULT_CHECKPOINT))
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=0,
        help="stop cleanly after this many arm attempts (0 = no cap); one "
        "attempt runs every step of the sample, so it can cost more than one "
        "provider request",
    )
    parser.add_argument(
        "--rerun",
        choices=("", "journeys", "all"),
        default="",
        help="drop cached results: multi-turn samples only, or everything",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="print the table from the checkpoint only (no model calls; regrades)",
    )
    args = parser.parse_args()

    if not (args.tenant and args.user):
        raise SystemExit("set EVAL_TENANT_ID and EVAL_USER_ID (EVAL_MEMBER_ID if different)")
    _BUDGET.limit = args.max_attempts
    _BUDGET.used = 0
    member_id = args.member or args.user

    fixtures = await load_fixtures(args.tenant)
    samples = build_samples(fixtures)
    if args.category:
        samples = [s for s in samples if s.category == args.category]
    if args.limit:
        samples = samples[: args.limit]
    if args.only:
        wanted = {item.strip() for item in args.only.split(",") if item.strip()}
        samples = [s for s in samples if s.id in wanted]
    samples = _repeat_samples(samples, args.repeat)
    if not samples:
        raise SystemExit("no samples selected")

    arms = [arm for arm in ("a", "b") if arm in args.arms]
    runners = {"a": _run_agent, "b": _run_team}

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # No implicit adoption of another run's checkpoint: a fresh ``--out`` must
    # start empty, otherwise a before/after comparison silently reuses results
    # measured under a different harness.
    saved: dict[str, dict] = json.loads(out_path.read_text()) if out_path.exists() else {}
    current_meta = _meta_snapshot(fixtures, args.tenant)
    drift = _fixtures_drift(saved, current_meta)
    if drift:
        print(f"warning: {drift}", flush=True)
    baseline_attempts = int((saved.get("_meta") or {}).get("attempts") or 0)

    def write_meta() -> None:
        saved["_meta"] = {
            **current_meta,
            "attempts": baseline_attempts + _BUDGET.used,
        }

    write_meta()
    if args.rerun and not args.summary:
        for sample in samples:
            if args.rerun == "all" or len(sample.steps) > 1:
                saved.pop(sample.id, None)
        out_path.write_text(json.dumps(saved, ensure_ascii=False, indent=1))

    rows: list[tuple[Sample, dict[str, list[ArmResult]]]] = []

    if args.summary:
        for sample in samples:
            cache = saved.get(sample.id) or {}
            if all(arm in cache for arm in arms):
                rows.append((sample, {arm: _restore(cache[arm]) for arm in arms}))
        _print_table(rows, arms)
        provider = sum(
            1
            for sample, results in rows
            for arm in arms
            if outcome(sample, results[arm]) == "provider"
        )
        print(f"\n{len(rows)}/{len(samples)} samples have every arm in {out_path}")
        if "_meta" in saved:
            print(f"attempts in the checkpoint: {baseline_attempts + _BUDGET.used}")
        else:
            print("attempts: unknown (checkpoint predates attempt accounting)")
        if provider:
            print(f"{provider} arm results were provider failures (excluded, not cached)")
        return

    keys = eval_keys()
    if keys:
        print(f"rotating {len(keys)} eval key(s)", flush=True)
    write_lock = asyncio.Lock()
    # One slot per sample, not per arm: a comparison is only useful when both
    # arms of the same sample run, so never queue A calls ahead of their B.
    semaphore = asyncio.Semaphore(max(1, args.concurrency))
    stopped = asyncio.Event()
    stop_reason = ["daily quota exhausted"]
    completed = 0
    skipped = 0

    async def run_sample(
        sample: Sample,
    ) -> tuple[Sample, dict[str, list[ArmResult]]] | None:
        nonlocal completed, skipped
        cache = saved.get(sample.id) or {}
        pending = [arm for arm in arms if arm not in cache]
        stalling = False
        if pending:
            async with semaphore:
                if stopped.is_set():
                    skipped += 1
                    return None
                if args.max_attempts and _BUDGET.used >= args.max_attempts:
                    stop_reason[0] = f"attempt budget reached ({args.max_attempts})"
                    stopped.set()
                results: dict[str, list[ArmResult]] = {
                    arm: _restore(cache[arm]) for arm in arms if arm in cache
                }
                for arm in pending:
                    if stopped.is_set():
                        stalling = True
                        break
                    try:
                        resolved = await _with_retry(
                            runners[arm],
                            sample,
                            (args.user, args.tenant, member_id),
                            args.attempts,
                            keys,
                            _BUDGET,
                        )
                    except _BudgetStop:
                        stop_reason[0] = f"attempt budget reached ({args.max_attempts})"
                        stopped.set()
                        stalling = True
                        break
                    results[arm] = resolved
                    # A provider failure is not a result: leave it out of the
                    # checkpoint so the next run retries it instead of
                    # freezing it.
                    if outcome(sample, resolved) == "provider":
                        cache.pop(arm, None)
                    else:
                        cache[arm] = [asdict(item) for item in resolved]
                    if _stops_dispatch(resolved):
                        note = _quota_note(resolved)
                        print(
                            f"daily quota exhausted{': ' + note if note else ''}",
                            flush=True,
                        )
                        stop_reason[0] = "daily quota exhausted"
                        stopped.set()
                        break
        else:
            results = {arm: _restore(cache[arm]) for arm in arms}
        async with write_lock:
            saved[sample.id] = cache
            write_meta()
            out_path.write_text(json.dumps(saved, ensure_ascii=False, indent=1))
            if not stalling:
                completed += 1
                marks = _progress_marks(sample, results, arms)
                print(f"[{completed}/{len(samples)}] {sample.id:<12} {marks}", flush=True)
        if stalling or len(results) != len(arms):
            skipped += 1
            return None
        return sample, results

    finished = await asyncio.gather(*(run_sample(sample) for sample in samples))
    rows = [row for row in finished if row is not None]
    write_meta()
    if skipped:
        print(f"\nstopped early: {skipped} samples skipped, {stop_reason[0]}", flush=True)

    print()
    _print_table(rows, arms)
    print(
        f"\nattempts: {_BUDGET.used} this run, "
        f"{baseline_attempts + _BUDGET.used} in the checkpoint",
        flush=True,
    )
    print(f"\nartifact: {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
